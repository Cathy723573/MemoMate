import os
import json
import sqlite3
import requests
import time
from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import uuid

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# 确保上传目录存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 时间工具函数
def get_current_time_info():
    """获取当前时间的详细信息"""
    # 获取当前UTC时间
    utc_now = datetime.now(timezone.utc)
    
    # 获取本地时间（假设为中国时区 UTC+8）
    china_tz = timezone(timedelta(hours=8))
    local_now = utc_now.astimezone(china_tz)
    
    # 使用time包获取时间戳
    timestamp = time.time()
    
    return {
        'utc_time': utc_now,
        'local_time': local_now,
        'timestamp': timestamp,
        'formatted_time': local_now.strftime('%Y年%m月%d日 %H:%M:%S'),
        'date_only': local_now.strftime('%Y-%m-%d'),
        'time_only': local_now.strftime('%H:%M:%S'),
        'iso_format': local_now.isoformat(),
        'year': local_now.year,
        'month': local_now.month,
        'day': local_now.day,
        'hour': local_now.hour,
        'minute': local_now.minute,
        'second': local_now.second,
        'weekday': local_now.strftime('%A'),
        'weekday_cn': ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][local_now.weekday()],
        'month_cn': f'{local_now.month}月',
        'day_with_suffix': f'{local_now.day}日'
    }

# 辅助函数：获取格式化的当前时间字符串
def get_current_time_str():
    """获取用于数据库的当前时间字符串"""
    time_info = get_current_time_info()
    return time_info['local_time'].strftime('%Y-%m-%d %H:%M:%S')

# 在所有模板中注入当前时间
@app.context_processor
def inject_time():
    """为所有模板注入当前时间信息"""
    return {
        'current_time': get_current_time_info(),
        'server_timestamp': time.time()
    }

# 数据库初始化
def init_db():
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            email TEXT,
            role TEXT DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 为现有用户添加role字段
    try:
        cursor.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'role' not in columns:
            cursor.execute('ALTER TABLE users ADD COLUMN role TEXT DEFAULT "user"')
            # 设置第一个用户为管理员
            cursor.execute('UPDATE users SET role = "admin" WHERE id = 1')
    except sqlite3.Error as e:
        print(f"尝试为 users 添加 role 字段失败: {e}")
    
    # 为用户添加保密区密码相关字段
    try:
        cursor.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'vault_password_hash' not in columns:
            cursor.execute('ALTER TABLE users ADD COLUMN vault_password_hash TEXT')
        if 'vault_password_hint' not in columns:
            cursor.execute('ALTER TABLE users ADD COLUMN vault_password_hint TEXT')

    except sqlite3.Error as e:
        print(f"尝试为 users 添加保密区密码字段失败: {e}")
    
    # 配置表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS config (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            api_provider TEXT DEFAULT 'openrouter',
            api_key TEXT DEFAULT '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',
            text_model TEXT DEFAULT 'qwen/qwen-2.5-72b-instruct',
            image_model TEXT DEFAULT 'wan2.2-t2i-flash',
            backup_keys TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 为现有配置表添加backup_keys字段
    try:
        cursor.execute("PRAGMA table_info(config)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'backup_keys' not in columns:
            cursor.execute('ALTER TABLE config ADD COLUMN backup_keys TEXT')
            # 为已有的配置设置备用keys
            backup_keys_json = json.dumps({
                'dashscope': ['sk-cfdb51a7563c42c595f6f31f19e08c32', 'sk-cfdb51a7563c42c595f6f31f19e08c32']
            })
            cursor.execute('UPDATE config SET backup_keys = ?', (backup_keys_json,))
    except sqlite3.Error as e:
        print(f"尝试为 config 添加 backup_keys 字段失败: {e}")
    
    # 内容表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT,
            content TEXT,
            content_type TEXT,
            category TEXT,
            tags TEXT,
            priority INTEGER DEFAULT 1,
            due_date TEXT,
            due_time TEXT,
            is_completed BOOLEAN DEFAULT FALSE,
            file_path TEXT,
            is_encrypted BOOLEAN DEFAULT FALSE,
            shared_with TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')

    # 内容分区（子分类）表 - 用户可为各看板添加自定义分类标签
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS subcategories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            category TEXT,
            name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, category, name)
        )
    ''')

    # 自定义看板表（规则-极简版本：按关键字触发）
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS custom_boards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            name TEXT,
            rules_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, name)
        )
    ''')

    # 确保 content 表存在 sub_category 字段
    try:
        cursor.execute("PRAGMA table_info(content)")
        columns = [row[1] for row in cursor.fetchall()]
        if 'sub_category' not in columns:
            cursor.execute('ALTER TABLE content ADD COLUMN sub_category TEXT')
        if 'is_deleted' not in columns:
            cursor.execute('ALTER TABLE content ADD COLUMN is_deleted BOOLEAN DEFAULT FALSE')
        if 'deleted_at' not in columns:
            cursor.execute('ALTER TABLE content ADD COLUMN deleted_at TIMESTAMP')
    except sqlite3.Error as e:
        print(f"尝试为 content 添加 sub_category 字段失败: {e}")

    # 回收站表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recycle_bin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            content_id INTEGER,
            snapshot_json TEXT,
            deleted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 对话历史表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message TEXT,
            response TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 分享链接表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS board_shares (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            share_id TEXT UNIQUE NOT NULL,
            user_id INTEGER,
            category TEXT NOT NULL,
            permission_level TEXT NOT NULL DEFAULT 'view',
            expires_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # 分享评论表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS share_comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            share_id TEXT NOT NULL,
            content_id INTEGER NOT NULL,
            commenter_name TEXT,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (content_id) REFERENCES content (id)
        )
    ''')
    
    # 添加数据库索引以提升日历视图查询性能
    try:
        # 为用户ID和分类组合创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_user_category ON content (user_id, category)")
        # 为截止日期创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_due_date ON content (due_date)")
        # 为创建时间创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_created_at ON content (created_at)")
        # 为删除状态创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_is_deleted ON content (is_deleted)")
        # 为用户ID、分类和日期的组合查询创建复合索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_calendar_query ON content (user_id, category, due_date)")
        print("已添加数据库索引以提升查询性能")
    except sqlite3.Error as e:
        print(f"添加数据库索引失败: {e}")
    
    conn.commit()
    conn.close()

# 获取用户配置
def get_user_config(user_id):
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM config WHERE user_id = ?', (user_id,))
    config = cursor.fetchone()
    conn.close()
    
    if config:
        backup_keys = {}
        try:
            if config[6]:  # backup_keys字段
                backup_keys = json.loads(config[6])
        except (json.JSONDecodeError, IndexError):
            backup_keys = {}
            
        return {
            'api_provider': config[2] or 'openrouter',
            'api_key': config[3] or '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',
            'text_model': config[4] or 'qwen/qwen-2.5-72b-instruct',
            'image_model': config[5] or 'wan2.2-t2i-flash',
            'backup_keys': backup_keys
        }
    
    # 默认配置，包含备用keys
    return {
        'api_provider': 'openrouter',
        'api_key': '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',
        'text_model': 'qwen/qwen-2.5-72b-instruct',
        'image_model': 'wan2.2-t2i-flash',
        'backup_keys': {
            'dashscope': ['sk-cfdb51a7563c42c595f6f31f19e08c32', 'sk-cfdb51a7563c42c595f6f31f19e08c32']
        }
    }

# API连接测试
def test_api_connection(api_provider, api_key, text_model):
    """测试API连接是否可用"""
    try:
        if api_provider == 'openrouter':
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': text_model,
                'messages': [
                    {
                        'role': 'user',
                        'content': '测试连接'
                    }
                ],
                'max_tokens': 10
            }
            
            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers=headers,
                json=data,
                timeout=10
            )
            
            return response.status_code == 200
            
        elif api_provider == 'dashscope':
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': text_model,
                'messages': [
                    {
                        'role': 'user',
                        'content': '测试连接'
                    }
                ]
            }
            
            response = requests.post(
                'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
                headers=headers,
                json=data,
                timeout=10
            )
            
            return response.status_code == 200
            
    except Exception as e:
        print(f"API测试失败: {e}")
        return False
    
    return False

# AI内容分类（增强版，支持自动备用API切换）
def classify_content(content, config):
    if not config['api_key']:
        return classify_content_local(content)
    
    # 尝试主API
    result = try_classify_with_api(content, config['api_provider'], config['api_key'], config['text_model'])
    if result:
        return result
    
    # 主API失败，尝试备用APIs
    backup_keys = config.get('backup_keys', {})
    
    # 如果主API是openrouter，尝试dashscope备用
    if config['api_provider'] == 'openrouter' and 'dashscope' in backup_keys:
        print("OpenRouter API失败，尝试阿里云百炼备用API...")
        for backup_key in backup_keys['dashscope']:
            result = try_classify_with_api(content, 'dashscope', backup_key, 'qwen-plus')
            if result:
                print(f"使用阿里云百炼备用API成功")
                return result
    
    # 如果主API是dashscope，且有openrouter备用
    elif config['api_provider'] == 'dashscope' and 'openrouter' in backup_keys:
        print("阿里云百炼API失败，尝试OpenRouter备用API...")
        for backup_key in backup_keys['openrouter']:
            result = try_classify_with_api(content, 'openrouter', backup_key, 'qwen/qwen-2.5-72b-instruct')
            if result:
                print(f"使用OpenRouter备用API成功")
                return result
    
    # 所有API都失败，使用本地分类
    print("所有API均失败，使用本地分类机制")
    return classify_content_local(content)

def try_classify_with_api(content, api_provider, api_key, text_model):
    """尝试使用指定API进行分类"""
    try:
        # 获取当前准确的日期和时间信息
        current_time_info = get_current_time_info()
        current_date = current_time_info['date_only']  # YYYY-MM-DD 格式
        current_time = current_time_info['time_only']  # HH:MM:SS 格式
        current_weekday = current_time_info['weekday_cn']  # 中文星期
        current_formatted = current_time_info['formatted_time']  # 完整格式化时间
        
        system_prompt = f"""你是一个智能信息分类助手。请根据用户输入的内容，将其准确分类到以下看板之一，并提取相关标签。

【重要：当前系统时间信息】
- 当前日期: {current_date} ({current_weekday})
- 当前时间: {current_time}
- 完整时间: {current_formatted}

看板分类规则：
1. todo(待办) - 需要完成的任务、工作项、行动项、会议、安排、提醒等
   关键词：需要、要做、完成、任务、工作、办理、处理、解决、准备、联系、购买、学习、今天、明天、下周、月底、会议、活动、安排、提醒、日程、时间、点、分、小时、上午、下午、晚上
   
2. inspiration(备忘录) - 想法、创意、笔记、备忘、随想
   关键词：想法、创意、点子、灵感、想到、记住、备忘、笔记、随想、感悟、思考
   
3. links(链接) - 网址、链接、在线资源
   关键词：http、www、.com、.cn、链接、网址、网站、在线、访问
   
4. images(相册) - 图片、照片、截图、视觉内容
   关键词：图片、照片、截图、拍照、相片、图像、画面、视频
   
5. files(文件) - 文档、文件、资料
   关键词：文件、文档、PDF、Word、Excel、PPT、资料、报告、材料
   
6. password(保密) - 密码、账号、安全信息
   关键词：密码、账号、用户名、登录、账户、密钥、安全、凭证
   
7. default(默认) - 其他不明确分类的内容

请严格按照以下JSON格式返回结果：
{{
  "category": "分类名",
  "title": "内容标题（从内容中提取或生成，不超过20字）",
  "tags": ["标签1", "标签2"],
  "priority": 1,
  "due_date": "YYYY-MM-DD",
  "due_time": "HH:MM"
}}

注意：
- category必须是上述7种之一（没有calendar分类，所有时间相关的内容都归类为todo）
- title要简洁明了，体现内容主题
- tags最多3个，提取关键信息
- priority: 1(低) 2(中) 3(高)，根据紧急程度判断
- due_date和due_time只在有明确时间信息时填写，格式严格按照YYYY-MM-DD和HH:MM
- 如果没有时间信息，due_date和due_time设为null
- 对于相对时间，请严格基于当前日期 {current_date} ({current_weekday}) 计算：
  - "今天" = {current_date}
  - "明天" = 当前日期+1天
  - "后天" = 当前日期+2天
  - "下周一" = 下一个周一的日期（不是简单的+7天）
  - "下周二" = 下一个周二的日期
  - "下周" = 默认指下周一
- 时间点推断：
  - "上午"对应09:00，"下午"对应14:00，"晚上"对应19:00
  - "X点"需要结合上下文，如"11点"通常指11:00，除非明确说明下午/晚上
- 示例：如果用户说"今天11点开周会"，should返回 "due_date": "{current_date}", "due_time": "11:00"
"""
        
        if api_provider == 'dashscope':
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': text_model,
                'messages': [
                    {
                        'role': 'system',
                        'content': system_prompt
                    },
                    {
                        'role': 'user',
                        'content': f'请分类以下内容：{content}'
                    }
                ]
            }
            
            response = requests.post(
                'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
                headers=headers,
                json=data,
                timeout=15
            )
            
            if response.status_code == 200:
                result = response.json()
                content_text = result['choices'][0]['message']['content'].strip()
                return parse_classification_result(content_text, content)
        
        elif api_provider == 'openrouter':
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': text_model,
                'messages': [
                    {
                        'role': 'system',
                        'content': system_prompt
                    },
                    {
                        'role': 'user',
                        'content': f'请分类以下内容：{content}'
                    }
                ]
            }
            
            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers=headers,
                json=data,
                timeout=15
            )
            
            if response.status_code == 200:
                result = response.json()
                content_text = result['choices'][0]['message']['content'].strip()
                return parse_classification_result(content_text, content)
                
    except Exception as e:
        print(f"API分类失败 ({api_provider}): {e}")
        return None
    
    return None

def parse_classification_result(content_text, original_content):
    """解析分类结果"""
    try:
        # 提取JSON部分
        if '```json' in content_text:
            json_start = content_text.find('```json') + 7
            json_end = content_text.find('```', json_start)
            content_text = content_text[json_start:json_end].strip()
        elif '{' in content_text and '}' in content_text:
            json_start = content_text.find('{')
            json_end = content_text.rfind('}') + 1
            content_text = content_text[json_start:json_end]
        
        result_data = json.loads(content_text)
        
        # 验证必需字段
        if 'category' not in result_data:
            result_data['category'] = 'default'
        if 'title' not in result_data:
            result_data['title'] = original_content[:20]
        if 'tags' not in result_data:
            result_data['tags'] = []
        if 'priority' not in result_data:
            result_data['priority'] = 1
        
        return result_data
        
    except json.JSONDecodeError:
        print(f"JSON解析失败: {content_text}")
        return None


# 本地备用分类逻辑
def classify_content_local(content):
    content_lower = content.lower()
    
    # 关键词匹配规则
    todo_keywords = ['需要', '要做', '完成', '任务', '工作', '办理', '处理', '解决', '准备', '联系', '购买', '学习', '做', '今天', '明天', '下周', '下月', '会议', '活动', '安排', '提醒', '日程', '时间', '点', '分', '小时', '上午', '下午', '晚上', '月底', '周末']
    inspiration_keywords = ['想法', '创意', '点子', '灵感', '想到', '记住', '备忘', '笔记', '随想', '感悟', '思考', '记录']
    links_keywords = ['http', 'www', '.com', '.cn', '.org', '链接', '网址', '网站', '在线', '访问']
    images_keywords = ['图片', '照片', '截图', '拍照', '相片', '图像', '画面', '视频']
    files_keywords = ['文件', '文档', 'pdf', 'word', 'excel', 'ppt', '资料', '报告', '材料']
    password_keywords = ['密码', '账号', '用户名', '登录', '账户', '密钥', '安全', '凭证']
    
    # 计算匹配分数
    def calculate_score(keywords):
        score = 0
        for keyword in keywords:
            if keyword in content_lower:
                score += 1
        return score
    
    scores = {
        'todo': calculate_score(todo_keywords),
        'inspiration': calculate_score(inspiration_keywords),
        'links': calculate_score(links_keywords),
        'images': calculate_score(images_keywords),
        'files': calculate_score(files_keywords),
        'password': calculate_score(password_keywords)
    }
    
    # 找到最高分的分类
    best_category = max(scores, key=scores.get) if max(scores.values()) > 0 else 'default'
    
    # 生成简单标签
    tags = []
    if best_category == 'todo':
        if any(keyword in content_lower for keyword in ['重要', '紧急', '急']):
            tags.append('紧急')
        if any(keyword in content_lower for keyword in ['工作', '项目']):
            tags.append('工作')
    
    # 本地时间解析（简单版本）
    due_date = None
    due_time = None
    
    if best_category == 'todo':
        # 获取当前时间信息
        current_time_info = get_current_time_info()
        current_date = current_time_info['date_only']
        
        # 解析相对时间
        if '今天' in content_lower:
            due_date = current_date
        elif '明天' in content_lower:
            # 计算明天的日期
            today = datetime.strptime(current_date, '%Y-%m-%d')
            tomorrow = today + timedelta(days=1)
            due_date = tomorrow.strftime('%Y-%m-%d')
        elif '后天' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            day_after_tomorrow = today + timedelta(days=2)
            due_date = day_after_tomorrow.strftime('%Y-%m-%d')
        elif '下周一' in content_lower or '下个周一' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            # 计算下一个周一
            days_until_next_monday = (0 - today.weekday() + 7) % 7
            if days_until_next_monday == 0:  # 如果今天是周一，找下个周一
                days_until_next_monday = 7
            next_monday = today + timedelta(days=days_until_next_monday)
            due_date = next_monday.strftime('%Y-%m-%d')
        elif '下周二' in content_lower or '下个周二' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            # 计算下一个周二
            days_until_next_tuesday = (1 - today.weekday() + 7) % 7
            if days_until_next_tuesday == 0:  # 如果今天是周二，找下个周二
                days_until_next_tuesday = 7
            next_tuesday = today + timedelta(days=days_until_next_tuesday)
            due_date = next_tuesday.strftime('%Y-%m-%d')
        elif '下周三' in content_lower or '下个周三' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_wednesday = (2 - today.weekday() + 7) % 7
            if days_until_next_wednesday == 0:
                days_until_next_wednesday = 7
            next_wednesday = today + timedelta(days=days_until_next_wednesday)
            due_date = next_wednesday.strftime('%Y-%m-%d')
        elif '下周四' in content_lower or '下个周四' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_thursday = (3 - today.weekday() + 7) % 7
            if days_until_next_thursday == 0:
                days_until_next_thursday = 7
            next_thursday = today + timedelta(days=days_until_next_thursday)
            due_date = next_thursday.strftime('%Y-%m-%d')
        elif '下周五' in content_lower or '下个周五' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_friday = (4 - today.weekday() + 7) % 7
            if days_until_next_friday == 0:
                days_until_next_friday = 7
            next_friday = today + timedelta(days=days_until_next_friday)
            due_date = next_friday.strftime('%Y-%m-%d')
        elif '下周六' in content_lower or '下个周六' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_saturday = (5 - today.weekday() + 7) % 7
            if days_until_next_saturday == 0:
                days_until_next_saturday = 7
            next_saturday = today + timedelta(days=days_until_next_saturday)
            due_date = next_saturday.strftime('%Y-%m-%d')
        elif '下周日' in content_lower or '下个周日' in content_lower or '下周天' in content_lower:
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_sunday = (6 - today.weekday() + 7) % 7
            if days_until_next_sunday == 0:
                days_until_next_sunday = 7
            next_sunday = today + timedelta(days=days_until_next_sunday)
            due_date = next_sunday.strftime('%Y-%m-%d')
        elif '下周' in content_lower:
            # 泛指下周，默认为下周一
            today = datetime.strptime(current_date, '%Y-%m-%d')
            days_until_next_monday = (0 - today.weekday() + 7) % 7
            if days_until_next_monday == 0:
                days_until_next_monday = 7
            next_monday = today + timedelta(days=days_until_next_monday)
            due_date = next_monday.strftime('%Y-%m-%d')
        
        # 解析时间点
        import re
        time_patterns = [
            (r'上午.*?(\d{1,2})点', 'morning'),
            (r'下午.*?(\d{1,2})点', 'afternoon'),
            (r'晚上.*?(\d{1,2})点', 'evening'),
            (r'(\d{1,2}):(\d{2})', 'exact'),
            (r'(\d{1,2})点', 'default')
        ]
        
        for pattern, time_type in time_patterns:
            matches = re.findall(pattern, content_lower)
            if matches:
                if time_type == 'morning':
                    hour = int(matches[0])
                    due_time = f"{hour:02d}:00"
                elif time_type == 'afternoon':
                    hour = int(matches[0])
                    if hour <= 12:
                        hour += 12
                    due_time = f"{hour:02d}:00"
                elif time_type == 'evening':
                    hour = int(matches[0])
                    if hour <= 12:
                        hour += 12
                    due_time = f"{hour:02d}:00"
                elif time_type == 'exact':
                    hour, minute = matches[0]
                    due_time = f"{int(hour):02d}:{int(minute):02d}"
                else:  # default
                    hour = int(matches[0])
                    # 11点通常指上午11点，除非超过12点
                    if hour > 12:
                        hour = 12  # 防止无效时间
                    due_time = f"{hour:02d}:00"
                break
    
    return {
        'category': best_category,
        'title': content[:20],
        'tags': tags,
        'priority': 2 if '紧急' in content_lower or '急' in content_lower else 1,
        'due_date': due_date,
        'due_time': due_time
    }

# 路由定义
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['user_role'] = user[5] if len(user) > 5 and user[5] else 'user'  # 修复：role字段在索引5
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error='用户名或密码错误')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email', '')
        
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        try:
            password_hash = generate_password_hash(password)
            cursor.execute('INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)',
                         (username, password_hash, email))
            user_id = cursor.lastrowid
            
            # 创建默认配置
            cursor.execute('INSERT INTO config (user_id) VALUES (?)', (user_id,))
            
            conn.commit()
            conn.close()
            
            session['user_id'] = user_id
            session['username'] = username
            session['user_role'] = 'user'  # 新用户默认为普通用户
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('register.html', error='用户名已存在')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/recycle')
def recycle():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('recycle.html')


@app.route('/config', methods=['GET', 'POST'])
def config():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # 只有管理员才能访问设置页面
    if session.get('user_role') != 'admin':
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        try:
            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'error': '请求数据为空'}), 400
            
            # 安全获取参数，提供默认值
            api_provider = data.get('api_provider', 'openrouter')
            api_key = data.get('api_key', '')
            text_model = data.get('text_model', 'qwen/qwen-2.5-72b-instruct')
            image_model = data.get('image_model', 'wan2.2-t2i-flash')
            backup_keys = data.get('backup_keys', {})
            
            # 验证必需参数
            if not api_key.strip():
                return jsonify({'success': False, 'error': 'API密钥不能为空'}), 400
            
            # 先测试API连接
            if not test_api_connection(api_provider, api_key, text_model):
                return jsonify({'success': False, 'error': '无法连接到指定的API，请检查密钥和配置'}), 400
            
            conn = sqlite3.connect('memomate.db')
            cursor = conn.cursor()
            
            backup_keys_json = json.dumps(backup_keys) if backup_keys else None
            
            cursor.execute('''
                UPDATE config SET 
                api_provider = ?, api_key = ?, text_model = ?, image_model = ?, backup_keys = ?
                WHERE user_id = ?
            ''', (api_provider, api_key, text_model, image_model, backup_keys_json, session['user_id']))
            
            if cursor.rowcount == 0:
                cursor.execute('''
                    INSERT INTO config (user_id, api_provider, api_key, text_model, image_model, backup_keys)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (session['user_id'], api_provider, api_key, text_model, image_model, backup_keys_json))
            
            conn.commit()
            conn.close()
            
            print(f"用户 {session['user_id']} 配置保存成功")
            return jsonify({'success': True})
            
        except sqlite3.Error as e:
            print(f"数据库错误: {e}")
            return jsonify({'success': False, 'error': '数据库操作失败'}), 500
        except Exception as e:
            print(f"配置保存异常: {e}")
            return jsonify({'success': False, 'error': '配置保存失败'}), 500
    
    config_data = get_user_config(session['user_id'])
    return render_template('config.html', config=config_data)

@app.route('/api/test-connection', methods=['POST'])
def test_connection():
    """API连接测试端点"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    # 只有管理员才能测试API
    if session.get('user_role') != 'admin':
        return jsonify({'error': '权限不足'}), 403
    
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据为空'}), 400
    
    api_provider = data.get('api_provider')
    api_key = data.get('api_key')
    text_model = data.get('text_model')
    
    if not api_provider or not api_key or not text_model:
        return jsonify({'error': '缺少必需参数'}), 400
    
    success = test_api_connection(api_provider, api_key, text_model)
    
    return jsonify({
        'success': success,
        'message': 'API连接成功' if success else 'API连接失败，请检查配置'
    })

@app.route('/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    message = data.get('message', '')
    forced_category = data.get('category')  # 可选：前端强制分类
    forced_sub_category = data.get('sub_category')  # 可选：前端指定子分类
    
    # 获取用户配置
    config = get_user_config(session['user_id'])
    
    # AI分类或强制分类
    classification = classify_content(message, config)
    valid_categories = {
        'todo', 'inspiration', 'links', 'images', 'files', 'password', 'default', 'custom'
    }
    if forced_category in valid_categories:
        classification['category'] = forced_category

    # 简单自定义看板规则：若命中关键字，则归入 custom 看板，并以看板名称作为子分类
    try:
        conn_rules = sqlite3.connect('memomate.db')
        rule_cur = conn_rules.cursor()
        rule_cur.execute('SELECT name, rules_json FROM custom_boards WHERE user_id = ?', (session['user_id'],))
        rows = rule_cur.fetchall()
        conn_rules.close()

        for name, rules_json in rows:
            try:
                rules = json.loads(rules_json) if rules_json else {}
            except json.JSONDecodeError:
                rules = {}
            keywords = rules.get('keywords', []) if isinstance(rules, dict) else []
            if any(kw and kw in message for kw in keywords):
                classification['category'] = 'custom'
                forced_sub_category = name
                break
    except Exception as e:
        print(f"自定义看板规则匹配失败: {e}")
    
    # 保存内容
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 构建插入SQL - 使用统一的时间函数
    current_time = get_current_time_str()
    is_encrypted = True if classification.get('category') == 'password' else False
    cursor.execute('''
        INSERT INTO content (
            user_id, title, content, content_type, category, tags,
            due_date, due_time, priority, is_encrypted, sub_category,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        session['user_id'],
        classification.get('title', message[:20]),
        message,
        'text',
        classification['category'],
        json.dumps(classification.get('tags', [])),
        classification.get('due_date'),
        classification.get('due_time'),
        classification.get('priority', 1),
        1 if is_encrypted else 0,
        forced_sub_category,
        current_time,
        current_time
    ))

    content_id = cursor.lastrowid

    # 如果是待办类型，同步一份到日历作为时间维度参考
    if classification.get('category') == 'todo':
        cursor.execute('''
            INSERT INTO content (
                user_id, title, content, content_type, category, tags,
                due_date, due_time, priority, is_encrypted, sub_category,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'],
            classification.get('title', message[:20]),
            message,
            'text',
            'calendar',
            json.dumps(classification.get('tags', [])),
            classification.get('due_date'),
            classification.get('due_time'),
            classification.get('priority', 1),
            0,
            None,
            current_time,
            current_time
        ))
    
    # 生成友好的回复消息
    category_names = {
        'calendar': '日历',
        'todo': '待办事项',
        'inspiration': '备忘录',
        'links': '链接收集',
        'images': '相册',
        'files': '文件收集',
        'password': '保密区',
        'default': '默认看板',
        'custom': '自定义看板'
    }
    
    # 特殊处理自定义看板显示名称
    if classification['category'] == 'custom' and forced_sub_category:
        category_name = f"自定义看板：{forced_sub_category}"
    else:
        category_name = category_names.get(classification['category'], '默认看板')
    
    # 简洁的回复格式
    response_text = f"已将内容保存到【{category_name}】"
    
    # 保存对话历史
    current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
    cursor.execute('''
        INSERT INTO conversations (user_id, message, response, created_at)
        VALUES (?, ?, ?, ?)
    ''', (session['user_id'], message, response_text, current_time))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'response': response_text,
        'classification': classification,
        'content_id': content_id
    })

@app.route('/kanban')
def kanban():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    # 获取各类看板数据
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT category, COUNT(*) as count 
        FROM content 
        WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        GROUP BY category
    ''', (session['user_id'],))
    
    stats = dict(cursor.fetchall())
    
    cursor.execute('''
        SELECT * FROM content 
        WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ORDER BY created_at DESC 
        LIMIT 50
    ''', (session['user_id'],))
    
    content_list = cursor.fetchall()
    conn.close()
    
    return render_template('kanban.html', stats=stats, content_list=content_list)

@app.route('/api/content/<category>')
def get_content_by_category(category):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    # 保密区需要密码验证
    if category == 'password':
        if not session.get('vault_unlocked'):
            return jsonify({'error': '需要验证保密区密码', 'require_vault_auth': True}), 403
    
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        sub_category = request.args.get('sub_category', None)
        limit = request.args.get('limit', None)
        
        # 构建基本查询
        base_query = '''
            SELECT * FROM content 
            WHERE user_id = ? AND category = ? AND (is_deleted IS NULL OR is_deleted = 0)
        '''
        params = [session['user_id'], category]
        
        # 添加子分类条件
        if sub_category and sub_category != '':
            base_query += ' AND sub_category = ?'
            params.append(sub_category)
        else:
            base_query += ' AND (sub_category IS NULL OR sub_category = "")'
        
        # 添加排序
        base_query += ' ORDER BY created_at DESC'
        
        # 添加限制条数
        if limit and limit.isdigit():
            base_query += ' LIMIT ?'
            params.append(int(limit))
        
        cursor.execute(base_query, params)
        
        content = cursor.fetchall()
        conn.close()
        
        print(f"为用户 {session['user_id']} 加载类别 '{category}' 的内容，共 {len(content)} 条记录")
        
    except sqlite3.Error as e:
        print(f"数据库查询错误: {e}")
        return jsonify({'error': '数据库查询失败'}), 500
    
    # 转换为字典格式
    content_list = []
    for item in content:
        try:
            tags = []
            if item[6]:
                try:
                    tags = json.loads(item[6])
                except json.JSONDecodeError:
                    tags = []
            
            # 修复字段索引映射（基于实际数据库结构）
            # 实际字段顺序：id, user_id, title, content, content_type, category, tags, file_path, is_encrypted, shared_with, created_at, updated_at, due_date, due_time, priority, is_completed, completed_at, sub_category, is_deleted, deleted_at
            content_list.append({
                'id': item[0],
                'title': item[2] if item[2] else (item[3][:20] if item[3] else '无标题'),
                'content': item[3] or '',
                'content_type': item[4] or 'text',
                'category': item[5] or 'default',
                'tags': tags,
                'priority': item[14] if item[14] is not None else 1,  # priority在索引14
                'due_date': item[12],  # due_date在索引12
                'due_time': item[13],  # due_time在索引13
                'is_completed': bool(item[15]) if item[15] is not None else False,  # is_completed在索引15
                'file_path': item[7] or '',  # file_path在索引7
                'created_at': item[10],  # created_at在索引10
                'updated_at': item[11],  # updated_at在索引11
                'sub_category': item[17] if len(item) > 17 else ''  # sub_category在索引17
            })
        except (IndexError, TypeError) as e:
            print(f"处理内容项时出错: {e}, item: {item}")
            # 跳过有问题的记录，避免整个API失败
            continue
    
    return jsonify({
        'success': True,
        'data': content_list
    })

@app.route('/api/subcategories')
def get_subcategories():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    category = request.args.get('category', '')
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM subcategories WHERE user_id = ? AND category = ? ORDER BY name ASC', (session['user_id'], category))
    rows = cursor.fetchall()
    conn.close()
    return jsonify({'subcategories': [r[0] for r in rows]})

@app.route('/api/categories/<category>/subcategories')
def get_category_subcategories(category):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM subcategories WHERE user_id = ? AND category = ? ORDER BY name ASC', (session['user_id'], category))
    rows = cursor.fetchall()
    conn.close()
    
    # 直接返回子分类列表（不包装在对象中）
    return jsonify([r[0] for r in rows])

@app.route('/api/subcategories', methods=['POST'])
def add_subcategory():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    category = data.get('category', '')
    name = (data.get('name') or data.get('subcategory') or '').strip()
    if not category or not name:
        return jsonify({'error': '参数不完整'}), 400
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT OR IGNORE INTO subcategories (user_id, category, name) VALUES (?, ?, ?)', (session['user_id'], category, name))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'error': f'数据库错误: {e}'}), 500

@app.route('/api/categories/subcategories', methods=['POST'])
def add_category_subcategory():
    """专门为聊天界面添加新分类的API"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json() or {}
    category = data.get('category', '')
    subcategory = (data.get('subcategory') or '').strip()
    
    if not category or not subcategory:
        return jsonify({'error': '参数不完整'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    try:
        # 检查是否已存在
        cursor.execute('SELECT id FROM subcategories WHERE user_id = ? AND category = ? AND name = ?', 
                      (session['user_id'], category, subcategory))
        existing = cursor.fetchone()
        
        if existing:
            conn.close()
            return jsonify({'error': '分类已存在'}), 400
        
        # 添加新分类
        cursor.execute('INSERT INTO subcategories (user_id, category, name) VALUES (?, ?, ?)', 
                      (session['user_id'], category, subcategory))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': '分类添加成功'})
        
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'error': f'数据库错误: {e}'}), 500

@app.route('/api/content/set_subcategory', methods=['POST'])
def set_content_subcategory():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    content_id = data.get('id')
    sub_category = (data.get('sub_category') or '').strip()
    if not content_id:
        return jsonify({'error': '缺少内容ID'}), 400
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    # 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute('''
        UPDATE content SET sub_category = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
    ''', (sub_category, current_time, content_id, session['user_id']))
    if cursor.rowcount > 0:
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    else:
        conn.close()
        return jsonify({'error': '更新失败'}), 400

@app.route('/api/time')
def get_current_time():
    """API端点：获取当前服务器时间"""
    time_info = get_current_time_info()
    return jsonify({
        'timestamp': time_info['timestamp'],
        'formatted_time': time_info['formatted_time'],
        'date_only': time_info['date_only'],
        'time_only': time_info['time_only'],
        'iso_format': time_info['iso_format'],
        'year': time_info['year'],
        'month': time_info['month'],
        'day': time_info['day'],
        'hour': time_info['hour'],
        'minute': time_info['minute'],
        'second': time_info['second'],
        'weekday_cn': time_info['weekday_cn'],
        'month_cn': time_info['month_cn'],
        'day_with_suffix': time_info['day_with_suffix']
    })

@app.route('/api/classify-content', methods=['POST'])
def classify_content_api():
    """重新分类内容API（用于编辑事项后重新分类）"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content = data.get('content', '')
    update_id = data.get('update_id')  # 要更新的内容ID
    
    if not content:
        return jsonify({'error': '内容不能为空'}), 400
    
    try:
        # 获取用户配置
        config = get_user_config(session['user_id'])
        
        # 进行AI分类
        classification = classify_content(content, config)
        
        # 如果提供了update_id，则更新现有内容的分类信息
        if update_id:
            conn = sqlite3.connect('memomate.db')
            cursor = conn.cursor()
            
            # 获取当前时间
            current_time = get_current_time_str()
            
            # 更新分类相关字段
            cursor.execute('''
                UPDATE content 
                SET category = ?, tags = ?, due_date = ?, due_time = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
            ''', (
                classification.get('category', 'default'),
                classification.get('tags', ''),
                classification.get('due_date'),
                classification.get('due_time'),
                current_time,
                update_id,
                session['user_id']
            ))
            
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True,
                'classification': classification,
                'message': '重新分类成功'
            })
        else:
            # 仅返回分类结果，不更新数据库
            return jsonify({
                'success': True,
                'classification': classification
            })
            
    except Exception as e:
        print(f"重新分类失败: {e}")
        return jsonify({'error': f'分类失败: {str(e)}'}), 500

@app.route('/api/debug/classify', methods=['POST'])
def debug_classify():
    """调试API：测试AI分类功能和时间解析"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content = data.get('content', '')
    
    if not content:
        return jsonify({'error': '内容不能为空'}), 400
    
    # 获取用户配置
    config = get_user_config(session['user_id'])
    
    # 获取当前时间信息
    current_time_info = get_current_time_info()
    
    # 进行AI分类
    classification = classify_content(content, config)
    
    return jsonify({
        'input_content': content,
        'current_time_info': {
            'formatted_time': current_time_info['formatted_time'],
            'date_only': current_time_info['date_only'],
            'time_only': current_time_info['time_only'],
            'weekday_cn': current_time_info['weekday_cn']
        },
        'classification_result': classification,
        'database_time_string': get_current_time_str()
    })

@app.route('/api/calendar/events', methods=['GET'])
def get_calendar_events():
    """优化的日历事件API - 批量获取指定日期范围的事件"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    # 获取参数
    start_date = request.args.get('start_date')  # YYYY-MM-DD
    end_date = request.args.get('end_date')      # YYYY-MM-DD
    
    if not start_date or not end_date:
        return jsonify({'error': '缺少日期参数'}), 400
    
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        # 优化的查询：一次性获取指定日期范围内的所有相关事件
        # 包括日历分类和待办事项分类的数据
        query = '''
            SELECT id, title, content, category, due_date, due_time, priority, 
                   is_completed, created_at, updated_at, sub_category, tags
            FROM content 
            WHERE user_id = ? 
            AND category IN ('calendar', 'todo')
            AND (is_deleted IS NULL OR is_deleted = 0)
            AND (
                (due_date IS NOT NULL AND due_date BETWEEN ? AND ?) OR
                (due_date IS NULL AND DATE(created_at) BETWEEN ? AND ?)
            )
            ORDER BY 
                CASE WHEN due_date IS NOT NULL THEN due_date ELSE DATE(created_at) END,
                CASE WHEN due_time IS NOT NULL THEN due_time ELSE '00:00' END
        '''
        
        print(f"执行查询，用户ID: {session['user_id']}, 日期范围: {start_date} 到 {end_date}")
        
        cursor.execute(query, (
            session['user_id'], 
            start_date, end_date,
            start_date, end_date
        ))
        
        events = cursor.fetchall()
        conn.close()
        
        # 按日期组织数据
        events_by_date = {}
        
        print(f"开始处理 {len(events)} 个事件数据")
        
        for event in events:
            try:
                # 解析标签
                tags = []
                if event[11]:  # tags字段
                    try:
                        tags = json.loads(event[11])
                    except json.JSONDecodeError:
                        tags = []
                
                # 确定事件日期
                event_date = event[4] if event[4] else event[8][:10]  # due_date或created_at的日期部分
                
                if event_date not in events_by_date:
                    events_by_date[event_date] = []
                
                event_data = {
                    'id': event[0],
                    'title': event[1] or (event[2][:20] if event[2] else '无标题'),
                    'content': event[2] or '',
                    'category': event[3],
                    'due_date': event[4],
                    'due_time': event[5],
                    'priority': event[6] if event[6] is not None else 1,
                    'is_completed': bool(event[7]) if event[7] is not None else False,
                    'created_at': event[8],
                    'updated_at': event[9],
                    'sub_category': event[10] or '',
                    'tags': tags
                }
                
                events_by_date[event_date].append(event_data)
                print(f"事件 {event[0]} 分配到日期 {event_date}: {event_data['title']}")
                
            except (IndexError, TypeError) as e:
                print(f"处理事件数据时出错: {e}, event: {event}")
                continue
        
        print(f"按日期组织的事件数据: {events_by_date}")
        
        return jsonify({
            'success': True,
            'events_by_date': events_by_date,
            'total_events': len(events),
            'date_range': f"{start_date} 到 {end_date}"
        })
        
    except Exception as e:
        print(f"获取日历事件错误: {e}")
        return jsonify({'error': '获取事件失败'}), 500

@app.route('/api/debug/todo-calendar-sync', methods=['GET'])
def debug_todo_calendar_sync():
    """调试API：检查待办事项和日历同步状态"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    try:
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        # 获取今天的日期
        today = get_current_time_info()['date_only']
        
        # 查询待办事项
        cursor.execute('''
            SELECT id, title, content, due_date, due_time, priority, is_completed, created_at
            FROM content 
            WHERE user_id = ? AND category = 'todo' AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY created_at DESC LIMIT 10
        ''', (session['user_id'],))
        todo_items = cursor.fetchall()
        
        # 查询日历事项
        cursor.execute('''
            SELECT id, title, content, due_date, due_time, priority, is_completed, created_at
            FROM content 
            WHERE user_id = ? AND category = 'calendar' AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY created_at DESC LIMIT 10
        ''', (session['user_id'],))
        calendar_items = cursor.fetchall()
        
        conn.close()
        
        # 格式化返回结果
        todo_list = []
        for item in todo_items:
            todo_list.append({
                'id': item[0],
                'title': item[1],
                'content': item[2],
                'due_date': item[3],
                'due_time': item[4],
                'priority': item[5],
                'is_completed': item[6],
                'created_at': item[7]
            })
        
        calendar_list = []
        for item in calendar_items:
            calendar_list.append({
                'id': item[0],
                'title': item[1],
                'content': item[2],
                'due_date': item[3],
                'due_time': item[4],
                'priority': item[5],
                'is_completed': item[6],
                'created_at': item[7]
            })
        
        return jsonify({
            'success': True,
            'today': today,
            'todo_items': todo_list,
            'calendar_items': calendar_list,
            'todo_count': len(todo_list),
            'calendar_count': len(calendar_list)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/api/stats')
def get_stats():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT category, COUNT(*) as count 
        FROM content 
        WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        GROUP BY category
    ''', (session['user_id'],))
    
    stats = dict(cursor.fetchall())
    
    # 计算总数
    cursor.execute('SELECT COUNT(*) FROM content WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)', (session['user_id'],))
    total = cursor.fetchone()[0]
    
    conn.close()
    
    stats['total'] = total
    return jsonify(stats)

@app.route('/upload', methods=['POST'])
def upload_files():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    if 'files' not in request.files:
        return jsonify({'error': '没有文件'}), 400
    
    files = request.files.getlist('files')
    uploaded_files = []
    
    for file in files:
        if file.filename == '':
            continue
            
        filename = secure_filename(file.filename)
        # 添加时间戳防止文件名冲突 - 使用统一的时间函数
        time_info = get_current_time_info()
        timestamp = time_info['local_time'].strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        # 生成Web访问路径（使用正斜杠）
        web_path = f"static/uploads/{filename}"
        
        file.save(file_path)
        
        # 根据文件类型自动分类（优先后缀，其次 MIME）
        file_ext = filename.lower().split('.')[-1]
        if file_ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'heic', 'heif', 'tif', 'tiff', 'svg', 'jfif', 'avif', 'ico']:
            category = 'images'
        elif file_ext in ['pdf', 'doc', 'docx', 'txt', 'rtf', 'xls', 'xlsx', 'ppt', 'pptx', 'zip', 'rar', '7z']:
            category = 'files'
        else:
            category = 'files'

        # 如果后缀无法判断，但 MIME 为图片，则归为相册
        try:
            if hasattr(file, 'mimetype') and str(file.mimetype).startswith('image/'):
                category = 'images'
        except Exception:
            pass
        
        # 保存文件信息到数据库
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        # 使用Python time包获取当前时间
        current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO content (user_id, title, content, content_type, category, file_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], filename, f'上传的文件: {file.filename}', 
              'file', category, web_path, current_time, current_time))
        
        conn.commit()
        conn.close()
        
        uploaded_files.append({
            'filename': filename,
            'original_name': file.filename,
            'category': category
        })
    
    return jsonify({
        'success': True,
        'files': uploaded_files,
        'count': len(uploaded_files)
    })

@app.route('/api/search')
def search_content():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    query = request.args.get('q', '')
    category = request.args.get('category', '')
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    sql = '''
        SELECT * FROM content 
        WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0) AND (title LIKE ? OR content LIKE ?)
    '''
    params = [session['user_id'], f'%{query}%', f'%{query}%']
    
    if category:
        sql += ' AND category = ?'
        params.append(category)
    
    sql += ' ORDER BY created_at DESC LIMIT 50'
    
    cursor.execute(sql, params)
    content = cursor.fetchall()
    conn.close()
    
    # 转换为字典格式  
    content_list = []
    for item in content:
        try:
            # 安全获取tags
            tags = []
            if item[6]:
                try:
                    tags = json.loads(item[6]) if item[6] != '[]' else []
                except json.JSONDecodeError:
                    tags = []
            
            content_list.append({
                'id': item[0],
                'title': item[2] if item[2] else (item[3][:20] if item[3] else '无标题'),
                'content': item[3] or '',
                'content_type': item[4] or 'text',
                'category': item[5] or 'default',
                'tags': tags,
                'priority': item[14] if item[14] is not None else 1,  # priority在索引14
                'due_date': item[12],  # due_date在索引12
                'due_time': item[13],  # due_time在索引13
                'is_completed': bool(item[15]) if item[15] is not None else False,  # is_completed在索引15
                'file_path': item[7] or '',  # file_path在索引7
                'created_at': item[10]  # created_at在索引10
            })
        except (IndexError, TypeError) as e:
            print(f"处理搜索结果时出错: {e}, item: {item}")
            continue
    
    return jsonify(content_list)

@app.route('/api/content/delete', methods=['POST'])
def soft_delete_content():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    content_id = data.get('id')
    if not content_id:
        return jsonify({'error': '缺少内容ID'}), 400
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    # 读取原始内容
    cursor.execute('SELECT * FROM content WHERE id = ? AND user_id = ?', (content_id, session['user_id']))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': '内容不存在'}), 404
    # 标记删除 - 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute('''
        UPDATE content SET is_deleted = 1, deleted_at = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
    ''', (current_time, current_time, content_id, session['user_id']))
    # 备份快照
    try:
        colnames = [d[1] for d in sqlite3.connect('memomate.db').execute('PRAGMA table_info(content)')]
    except Exception:
        colnames = []
    snapshot = {}
    try:
        for i, col in enumerate(colnames):
            if i < len(row):
                snapshot[col] = row[i]
    except Exception:
        snapshot = {}
    cursor.execute('INSERT INTO recycle_bin (user_id, content_id, snapshot_json) VALUES (?, ?, ?)', (session['user_id'], content_id, json.dumps(snapshot, ensure_ascii=False)))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/recycle_bin')
def list_recycle_bin():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, content_id, snapshot_json, deleted_at FROM recycle_bin WHERE user_id = ? ORDER BY deleted_at DESC', (session['user_id'],))
    rows = cursor.fetchall()
    conn.close()
    items = []
    for rid, cid, snap, dt in rows:
        try:
            snap_obj = json.loads(snap) if snap else {}
        except json.JSONDecodeError:
            snap_obj = {}
        items.append({'id': rid, 'content_id': cid, 'snapshot': snap_obj, 'deleted_at': dt})
    return jsonify({'items': items})

@app.route('/api/recycle_bin/clear', methods=['POST'])
def clear_recycle_bin():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    # 永久删除对应内容并清空回收站
    cursor.execute('DELETE FROM content WHERE user_id = ? AND (is_deleted = 1)', (session['user_id'],))
    cursor.execute('DELETE FROM recycle_bin WHERE user_id = ?', (session['user_id'],))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/recycle_bin/restore_all', methods=['POST'])
def restore_all_recycle_bin():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    # 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute('UPDATE content SET is_deleted = 0, deleted_at = NULL, updated_at = ? WHERE user_id = ? AND (is_deleted = 1)', (current_time, session['user_id']))
    cursor.execute('DELETE FROM recycle_bin WHERE user_id = ?', (session['user_id'],))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/recycle_bin/restore', methods=['POST'])
def restore_selected():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    content_ids = data.get('content_ids', [])
    if not isinstance(content_ids, list) or len(content_ids) == 0:
        return jsonify({'error': '缺少选择项'}), 400
    placeholders = ','.join(['?'] * len(content_ids))
    params = content_ids + [session['user_id']]
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    # 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute(f'UPDATE content SET is_deleted = 0, deleted_at = NULL, updated_at = ? WHERE id IN ({placeholders}) AND user_id = ?', [current_time] + params)
    cursor.execute(f'DELETE FROM recycle_bin WHERE content_id IN ({placeholders}) AND user_id = ?', params)
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/recycle_bin/delete', methods=['POST'])
def delete_selected_permanently():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    content_ids = data.get('content_ids', [])
    if not isinstance(content_ids, list) or len(content_ids) == 0:
        return jsonify({'error': '缺少选择项'}), 400
    placeholders = ','.join(['?'] * len(content_ids))
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    cursor.execute(f'DELETE FROM content WHERE id IN ({placeholders}) AND user_id = ?', content_ids + [session['user_id']])
    cursor.execute(f'DELETE FROM recycle_bin WHERE content_id IN ({placeholders}) AND user_id = ?', content_ids + [session['user_id']])
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/conversations')
def get_conversations():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    page = int(request.args.get('page', 0))
    limit = int(request.args.get('limit', 20))
    offset = page * limit
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 使用子查询获取正确的分页和排序
    # 先按时间倒序取出指定页的数据，再按时间正序排列返回
    cursor.execute('''
        SELECT message, response, created_at FROM (
            SELECT message, response, created_at FROM conversations 
            WHERE user_id = ? 
            ORDER BY created_at DESC 
            LIMIT ? OFFSET ?
        ) ORDER BY created_at ASC
    ''', (session['user_id'], limit, offset))
    
    conversations = cursor.fetchall()
    conn.close()
    
    # 转换为字典格式
    conversation_list = []
    for conv in conversations:
        conversation_list.append({
            'message': conv[0],
            'response': conv[1],
            'created_at': conv[2]
        })
    
    return jsonify({
        'conversations': conversation_list,
        'page': page,
        'has_more': len(conversation_list) == limit
    })

@app.route('/api/toggle-todo', methods=['POST'])
def toggle_todo():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content_id = data.get('id')
    is_completed = data.get('is_completed', False)
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute('''
        UPDATE content 
        SET is_completed = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
    ''', (is_completed, current_time, content_id, session['user_id']))
    
    if cursor.rowcount > 0:
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    else:
        conn.close()
        return jsonify({'error': '操作失败'}), 400

@app.route('/api/content/<int:content_id>', methods=['GET'])
def get_content_by_id(content_id):
    """获取单个内容项的详细信息"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 获取内容详情 - 按照实际表结构顺序查询
        cursor.execute('''
            SELECT id, user_id, title, content, content_type, category, tags,
                   priority, due_date, due_time, is_completed, file_path,
                   is_encrypted, shared_with, created_at, updated_at, sub_category
            FROM content 
            WHERE id = ? AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (content_id, session['user_id']))
        
        item = cursor.fetchone()
        if not item:
            return jsonify({'error': '内容不存在或无权限'}), 404
        
        # 解析标签
        tags = []
        if item[6]:
            try:
                tags = json.loads(item[6])
            except json.JSONDecodeError:
                tags = []
        
        content_data = {
            'id': item[0],
            'title': item[2] or '',
            'content': item[3] or '',
            'content_type': item[4] or 'text',
            'category': item[5] or 'default',
            'tags': tags,
            'priority': item[7] if item[7] is not None else 1,  # priority在索引7
            'due_date': item[8],  # due_date在索引8
            'due_time': item[9],  # due_time在索引9
            'is_completed': bool(item[10]) if item[10] is not None else False,  # is_completed在索引10
            'file_path': item[11] or '',  # file_path在索引11
            'created_at': item[14],  # created_at在索引14
            'updated_at': item[15],  # updated_at在索引15
            'sub_category': item[16] if len(item) > 16 else ''  # sub_category在索引16
        }
        
        return jsonify({'success': True, 'content': content_data})
        
    except Exception as e:
        print(f"获取内容错误: {e}")
        return jsonify({'error': '获取失败'}), 500
    finally:
        conn.close()

@app.route('/api/content/<int:content_id>', methods=['PUT'])
def update_content_by_id(content_id):
    """更新内容项的完整信息"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    title = data.get('title', '').strip()
    content = data.get('content', '').strip()
    priority = data.get('priority', 1)
    due_date = data.get('due_date') or None
    due_time = data.get('due_time') or None
    tags = data.get('tags', '[]')
    is_completed = data.get('is_completed', False)
    
    # 验证必填字段
    if not title and not content:
        return jsonify({'error': '标题和内容不能都为空'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证内容所有权
        cursor.execute('''
            SELECT id FROM content 
            WHERE id = ? AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (content_id, session['user_id']))
        
        if not cursor.fetchone():
            return jsonify({'error': '内容不存在或无权限'}), 404
        
        # 更新内容 - 使用统一的时间函数
        current_time = get_current_time_str()
        cursor.execute('''
            UPDATE content 
            SET title = ?, content = ?, priority = ?, due_date = ?, due_time = ?, 
                tags = ?, is_completed = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        ''', (title or content[:20], content, priority, due_date, due_time, 
              tags, is_completed, current_time, content_id, session['user_id']))
        
        if cursor.rowcount > 0:
            conn.commit()
            return jsonify({'success': True, 'message': '更新成功'})
        else:
            return jsonify({'error': '更新失败'}), 400
        
    except Exception as e:
        print(f"更新内容错误: {e}")
        return jsonify({'error': '更新失败'}), 500
    finally:
        conn.close()

@app.route('/api/content/update-tags', methods=['POST'])
def update_content_tags():
    """更新内容的标签"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content_id = data.get('content_id')
    tags = data.get('tags', [])
    
    if not content_id:
        return jsonify({'error': '缺少内容ID'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证内容所有权
        cursor.execute('''
            SELECT id FROM content 
            WHERE id = ? AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (content_id, session['user_id']))
        
        if not cursor.fetchone():
            return jsonify({'error': '内容不存在或无权限'}), 404
        
        # 更新标签 - 使用统一的时间函数
        current_time = get_current_time_str()
        tags_json = json.dumps(tags, ensure_ascii=False)
        cursor.execute('''
            UPDATE content 
            SET tags = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        ''', (tags_json, current_time, content_id, session['user_id']))
        
        conn.commit()
        return jsonify({'success': True, 'tags': tags})
        
    except Exception as e:
        print(f"更新标签错误: {e}")
        return jsonify({'error': '更新失败'}), 500
    finally:
        conn.close()

@app.route('/api/save-conversation', methods=['POST'])
def save_conversation():
    """保存对话历史"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    message = data.get('message', '')
    response_text = data.get('response', '')
    
    if not message or not response_text:
        return jsonify({'error': '消息内容不能为空'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 使用Python time包获取当前时间
        current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO conversations (user_id, message, response, created_at)
            VALUES (?, ?, ?, ?)
        ''', (session['user_id'], message, response_text, current_time))
        
        conn.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"保存对话历史错误: {e}")
        return jsonify({'error': '保存失败'}), 500
    finally:
        conn.close()

# 保密区密码管理API
@app.route('/api/vault/check-password', methods=['POST'])
def check_vault_password():
    """检查保密区密码是否已设置"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT vault_password_hash, vault_password_hint
            FROM users 
            WHERE id = ?
        ''', (session['user_id'],))
        
        result = cursor.fetchone()
        has_password = bool(result and result[0])
        hint = result[1] if result else None
        
        return jsonify({
            'has_password': has_password,
            'hint': hint
        })
        
    except Exception as e:
        print(f"检查保密区密码错误: {e}")
        return jsonify({'error': '检查失败'}), 500
    finally:
        conn.close()

@app.route('/api/vault/set-password', methods=['POST'])
def set_vault_password():
    """设置保密区密码"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    password = data.get('password', '')
    hint = data.get('hint', '')
    
    if not password:
        return jsonify({'error': '密码不能为空'}), 400
    
    if len(password) < 4:
        return jsonify({'error': '密码长度至少4位'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 加密密码
        password_hash = generate_password_hash(password)
        
        cursor.execute('''
            UPDATE users 
            SET vault_password_hash = ?, vault_password_hint = ?
            WHERE id = ?
        ''', (password_hash, hint, session['user_id']))
        
        conn.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"设置保密区密码错误: {e}")
        return jsonify({'error': '设置失败'}), 500
    finally:
        conn.close()

@app.route('/api/vault/verify-password', methods=['POST'])
def verify_vault_password():
    """验证保密区密码"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    password = data.get('password', '')
    
    if not password:
        return jsonify({'error': '请输入密码'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT vault_password_hash
            FROM users 
            WHERE id = ?
        ''', (session['user_id'],))
        
        result = cursor.fetchone()
        if not result or not result[0]:
            return jsonify({'error': '未设置保密区密码'}), 400
        
        # 验证密码
        if check_password_hash(result[0], password):
            # 设置会话标记，表示已验证保密区密码
            session['vault_unlocked'] = True
            return jsonify({'success': True})
        else:
            return jsonify({'error': '密码错误'}), 400
        
    except Exception as e:
        print(f"验证保密区密码错误: {e}")
        return jsonify({'error': '验证失败'}), 500
    finally:
        conn.close()

@app.route('/api/vault/reset-password', methods=['POST'])
def reset_vault_password():
    """重置保密区密码（使用登录密码验证）"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    login_password = data.get('login_password', '')
    new_password = data.get('new_password', '')
    hint = data.get('hint', '')
    
    if not login_password or not new_password:
        return jsonify({'error': '请填写完整信息'}), 400
    
    if len(new_password) < 4:
        return jsonify({'error': '新密码长度至少4位'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证登录密码
        cursor.execute('''
            SELECT password_hash
            FROM users 
            WHERE id = ?
        ''', (session['user_id'],))
        
        result = cursor.fetchone()
        if not result or not check_password_hash(result[0], login_password):
            return jsonify({'error': '登录密码错误'}), 400
        
        # 设置新的保密区密码
        new_password_hash = generate_password_hash(new_password)
        cursor.execute('''
            UPDATE users 
            SET vault_password_hash = ?, vault_password_hint = ?
            WHERE id = ?
        ''', (new_password_hash, hint, session['user_id']))
        
        conn.commit()
        
        # 设置会话标记
        session['vault_unlocked'] = True
        
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"重置保密区密码错误: {e}")
        return jsonify({'error': '重置失败'}), 500
    finally:
        conn.close()


# 分享功能相关API
@app.route('/api/create-share', methods=['POST'])
def create_share():
    """创建分享链接"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    category = data.get('category')
    permission_level = data.get('permission_level', 'view')
    expires_days = data.get('expires_days', 7)  # 默认7天过期
    
    if not category:
        return jsonify({'error': '缺少分类参数'}), 400
    
    if permission_level not in ['view', 'comment', 'edit']:
        return jsonify({'error': '无效的权限级别'}), 400
    
    # 生成唯一的分享ID
    share_id = str(uuid.uuid4())[:8]  # 使用短UUID作为分享ID
    
    # 计算过期时间 - 使用time包
    expires_at = None
    if expires_days > 0:
        from datetime import datetime, timedelta
        current_time = datetime.fromtimestamp(time.time())
        expires_at = (current_time + timedelta(days=expires_days)).isoformat()
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO board_shares (share_id, user_id, category, permission_level, expires_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (share_id, session['user_id'], category, permission_level, expires_at))
        
        conn.commit()
        
        # 构建分享链接
        share_url = f"{request.url_root}share/{share_id}"
        
        return jsonify({
            'success': True,
            'share_id': share_id,
            'share_url': share_url,
            'permission_level': permission_level,
            'expires_at': expires_at
        })
        
    except sqlite3.Error as e:
        return jsonify({'error': f'创建分享链接失败: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/my-shares')
def get_my_shares():
    """获取用户的分享链接列表"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT share_id, category, permission_level, expires_at, created_at, is_active
        FROM board_shares
        WHERE user_id = ?
        ORDER BY created_at DESC
    ''', (session['user_id'],))
    
    shares = cursor.fetchall()
    conn.close()
    
    share_list = []
    for share in shares:
        share_url = f"{request.url_root}share/{share[0]}"
        share_list.append({
            'share_id': share[0],
            'category': share[1],
            'permission_level': share[2],
            'expires_at': share[3],
            'created_at': share[4],
            'is_active': bool(share[5]),
            'share_url': share_url
        })
    
    return jsonify({'shares': share_list})

@app.route('/api/update-share/<share_id>', methods=['PUT'])
def update_share(share_id):
    """更新分享链接设置"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    is_active = data.get('is_active')
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE board_shares 
        SET is_active = ?
        WHERE share_id = ? AND user_id = ?
    ''', (is_active, share_id, session['user_id']))
    
    if cursor.rowcount > 0:
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    else:
        conn.close()
        return jsonify({'error': '更新失败'}), 400

@app.route('/share/<share_id>')
def view_shared_board(share_id):
    """查看分享的看板"""
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 获取分享信息
    cursor.execute('''
        SELECT user_id, category, permission_level, expires_at, is_active
        FROM board_shares
        WHERE share_id = ?
    ''', (share_id,))
    
    share_info = cursor.fetchone()
    
    if not share_info:
        conn.close()
        return render_template('error.html', error_message='分享链接不存在'), 404
    
    user_id, category, permission_level, expires_at, is_active = share_info
    
    # 检查分享是否有效
    if not is_active:
        conn.close()
        return render_template('error.html', error_message='分享链接已被禁用'), 403
    
    # 检查是否过期
    if expires_at:
        from datetime import datetime
        expire_time = datetime.fromisoformat(expires_at)
        current_time = datetime.fromtimestamp(time.time())
        if current_time > expire_time:
            conn.close()
            return render_template('error.html', error_message='分享链接已过期'), 403
    
    # 获取分享者信息
    cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
    owner = cursor.fetchone()
    owner_name = owner[0] if owner else '未知用户'
    
    # 获取分类内容
    cursor.execute('''
        SELECT id, title, content, content_type, tags, priority, due_date, due_time, 
               is_completed, file_path, created_at, updated_at, sub_category
        FROM content
        WHERE user_id = ? AND category = ? AND is_deleted = 0
        ORDER BY created_at DESC
    ''', (user_id, category))
    
    content_list = cursor.fetchall()
    conn.close()
    
    # 转换为字典格式
    items = []
    for item in content_list:
        items.append({
            'id': item[0],
            'title': item[1],
            'content': item[2],
            'content_type': item[3],
            'category': category,
            'tags': json.loads(item[4]) if item[4] else [],
            'priority': item[5],
            'due_date': item[6],
            'due_time': item[7],
            'is_completed': bool(item[8]),
            'file_path': item[9],
            'created_at': item[10],
            'sub_category': item[12]
        })
    
    return render_template('shared_board.html',
                         share_id=share_id,
                         category=category,
                         permission_level=permission_level,
                         owner_name=owner_name,
                         items=items)

# 分享内容管理API
@app.route('/api/shared-content', methods=['POST'])
def add_shared_content():
    """在分享的看板中添加新内容（仅编辑权限）"""
    data = request.get_json()
    share_id = data.get('share_id')
    title = data.get('title')
    content = data.get('content')
    category = data.get('category')
    
    if not all([share_id, title, category]):
        return jsonify({'error': '缺少必要参数'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证分享权限
        cursor.execute('''
            SELECT user_id, permission_level, is_active, expires_at
            FROM board_shares
            WHERE share_id = ?
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '分享链接不存在'}), 404
        
        user_id, permission_level, is_active, expires_at = share_info
        
        # 检查权限
        if permission_level != 'edit':
            return jsonify({'error': '没有编辑权限'}), 403
        
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 添加内容 - 使用Python time包获取当前时间
        current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute('''
            INSERT INTO content (user_id, title, content, content_type, category, created_at, updated_at)
            VALUES (?, ?, ?, 'text', ?, ?, ?)
        ''', (user_id, title, content, category, current_time, current_time))
        
        conn.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
        
    except Exception as e:
        return jsonify({'error': f'添加失败: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/shared-content/<int:content_id>', methods=['PUT'])
def update_shared_content(content_id):
    """编辑分享看板中的内容（仅编辑权限）"""
    data = request.get_json()
    share_id = data.get('share_id')
    title = data.get('title')
    
    if not all([share_id, title]):
        return jsonify({'error': '缺少必要参数'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证分享权限
        cursor.execute('''
            SELECT bs.user_id, bs.permission_level, bs.is_active, bs.expires_at
            FROM board_shares bs
            JOIN content c ON c.user_id = bs.user_id
            WHERE bs.share_id = ? AND c.id = ?
        ''', (share_id, content_id))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '无效的分享链接或内容'}), 404
        
        user_id, permission_level, is_active, expires_at = share_info
        
        # 检查权限
        if permission_level != 'edit':
            return jsonify({'error': '没有编辑权限'}), 403
        
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 更新内容 - 使用统一的时间函数
        current_time = get_current_time_str()
        cursor.execute('''
            UPDATE content 
            SET title = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        ''', (title, current_time, content_id, user_id))
        
        if cursor.rowcount > 0:
            conn.commit()
            return jsonify({'success': True})
        else:
            return jsonify({'error': '更新失败'}), 400
        
    except Exception as e:
        return jsonify({'error': f'更新失败: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/shared-content/<int:content_id>', methods=['DELETE'])
def delete_shared_content(content_id):
    """删除分享看板中的内容（仅编辑权限）"""
    data = request.get_json()
    share_id = data.get('share_id')
    
    if not share_id:
        return jsonify({'error': '缺少分享ID'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证分享权限
        cursor.execute('''
            SELECT bs.user_id, bs.permission_level, bs.is_active, bs.expires_at
            FROM board_shares bs
            JOIN content c ON c.user_id = bs.user_id
            WHERE bs.share_id = ? AND c.id = ?
        ''', (share_id, content_id))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '无效的分享链接或内容'}), 404
        
        user_id, permission_level, is_active, expires_at = share_info
        
        # 检查权限
        if permission_level != 'edit':
            return jsonify({'error': '没有编辑权限'}), 403
        
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 软删除内容 - 使用Python time包获取当前时间
        current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute('''
            UPDATE content 
            SET is_deleted = 1, deleted_at = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        ''', (current_time, current_time, content_id, user_id))
        
        if cursor.rowcount > 0:
            conn.commit()
            return jsonify({'success': True})
        else:
            return jsonify({'error': '删除失败'}), 400
        
    except Exception as e:
        return jsonify({'error': f'删除失败: {str(e)}'}), 500
    finally:
        conn.close()

# 分享评论API
@app.route('/api/shared-comments', methods=['POST'])
def add_shared_comment():
    """为分享内容添加评论（评论和编辑权限）"""
    data = request.get_json()
    share_id = data.get('share_id')
    item_id = data.get('item_id')
    content = data.get('content')
    commenter_name = data.get('commenter_name', '匿名用户')
    
    if not all([share_id, item_id, content]):
        return jsonify({'error': '缺少必要参数'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证分享权限
        cursor.execute('''
            SELECT permission_level, is_active, expires_at
            FROM board_shares
            WHERE share_id = ?
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '分享链接不存在'}), 404
        
        permission_level, is_active, expires_at = share_info
        
        # 检查权限（评论或编辑权限）
        if permission_level not in ['comment', 'edit']:
            return jsonify({'error': '没有评论权限'}), 403
        
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 添加评论
        cursor.execute('''
            INSERT INTO share_comments (share_id, content_id, commenter_name, content)
            VALUES (?, ?, ?, ?)
        ''', (share_id, item_id, commenter_name, content))
        
        conn.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
        
    except Exception as e:
        return jsonify({'error': f'添加评论失败: {str(e)}'}), 500
    finally:
        conn.close()

@app.route('/api/shared-comments/<int:content_id>')
def get_shared_comments(content_id):
    """获取分享内容的评论"""
    share_id = request.args.get('share_id')
    
    if not share_id:
        return jsonify({'error': '缺少分享ID'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证分享权限
        cursor.execute('''
            SELECT permission_level, is_active, expires_at
            FROM board_shares
            WHERE share_id = ?
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '分享链接不存在'}), 404
        
        permission_level, is_active, expires_at = share_info
        
        # 检查权限（至少需要评论权限）
        if permission_level not in ['comment', 'edit']:
            return jsonify([])  # 没有权限的用户看不到评论
        
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 获取评论
        cursor.execute('''
            SELECT commenter_name, content, created_at
            FROM share_comments
            WHERE share_id = ? AND content_id = ?
            ORDER BY created_at ASC
        ''', (share_id, content_id))
        
        comments = cursor.fetchall()
        
        comment_list = []
        for comment in comments:
            comment_list.append({
                'commenter_name': comment[0],
                'content': comment[1],
                'created_at': comment[2]
            })
        
        return jsonify(comment_list)
        
    except Exception as e:
        return jsonify({'error': f'获取评论失败: {str(e)}'}), 500
    finally:
        conn.close()

# 文件下载路由
@app.route('/download/<int:content_id>')
def download_file(content_id):
    """下载文件"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 获取文件信息
        cursor.execute('''
            SELECT file_path, title, content
            FROM content
            WHERE id = ? AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (content_id, session['user_id']))
        
        file_info = cursor.fetchone()
        if not file_info:
            return jsonify({'error': '文件不存在'}), 404
        
        file_path, title, content = file_info
        
        if not file_path:
            return jsonify({'error': '该内容没有关联文件'}), 400
        
        # 构建实际文件路径
        actual_path = file_path.lstrip('/')
        full_path = os.path.join(app.root_path, actual_path)
        
        if not os.path.exists(full_path):
            return jsonify({'error': '文件不存在'}), 404
        
        # 获取原始文件名（从title或文件路径中提取）
        original_filename = title
        if not original_filename or original_filename == '无标题':
            original_filename = os.path.basename(file_path)
        
        from flask import send_file
        return send_file(full_path, as_attachment=True, download_name=original_filename)
        
    except Exception as e:
        print(f"文件下载错误: {e}")
        return jsonify({'error': '下载失败'}), 500
    finally:
        conn.close()

# 批量文件分享
@app.route('/api/share-files', methods=['POST'])
def share_files():
    """分享选中的文件"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content_ids = data.get('content_ids', [])
    
    if not content_ids:
        return jsonify({'error': '请选择要分享的文件'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 验证文件所有权
        placeholders = ','.join(['?'] * len(content_ids))
        cursor.execute(f'''
            SELECT id, title, file_path
            FROM content
            WHERE id IN ({placeholders}) AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', content_ids + [session['user_id']])
        
        files = cursor.fetchall()
        
        if len(files) != len(content_ids):
            return jsonify({'error': '部分文件不存在或无权限'}), 403
        
        # 生成分享ID
        share_id = str(uuid.uuid4())[:8]
        
        # 创建文件分享记录（复用board_shares表，category设为'files'） - 使用time包
        from datetime import timedelta
        current_time = datetime.fromtimestamp(time.time())
        expires_at = (current_time + timedelta(days=7)).isoformat()
        
        cursor.execute('''
            INSERT INTO board_shares (share_id, user_id, category, permission_level, expires_at)
            VALUES (?, ?, 'files', 'view', ?)
        ''', (share_id, session['user_id'], expires_at))
        
        # 记录具体分享的文件IDs（使用JSON存储在share_comments表的content字段）
        cursor.execute('''
            INSERT INTO share_comments (share_id, content_id, commenter_name, content)
            VALUES (?, 0, 'system', ?)
        ''', (share_id, json.dumps(content_ids)))
        
        conn.commit()
        
        share_url = f"{request.url_root}files/{share_id}"
        
        return jsonify({
            'success': True,
            'share_id': share_id,
            'share_url': share_url,
            'file_count': len(files)
        })
        
    except Exception as e:
        print(f"文件分享错误: {e}")
        return jsonify({'error': '分享失败'}), 500
    finally:
        conn.close()

# 文件分享页面
@app.route('/files/<share_id>')
def view_shared_files(share_id):
    """查看分享的文件"""
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 获取分享信息
        cursor.execute('''
            SELECT user_id, expires_at, is_active
            FROM board_shares
            WHERE share_id = ? AND category = 'files'
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        if not share_info:
            return render_template('error.html', error_message='分享链接不存在'), 404
        
        user_id, expires_at, is_active = share_info
        
        # 检查分享是否有效
        if not is_active:
            return render_template('error.html', error_message='分享链接已被禁用'), 403
        
        # 检查是否过期
        if expires_at:
            from datetime import datetime
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return render_template('error.html', error_message='分享链接已过期'), 403
        
        # 获取分享的文件IDs
        cursor.execute('''
            SELECT content
            FROM share_comments
            WHERE share_id = ? AND content_id = 0 AND commenter_name = 'system'
        ''', (share_id,))
        
        file_ids_data = cursor.fetchone()
        if not file_ids_data:
            return render_template('error.html', error_message='分享数据损坏'), 404
        
        try:
            file_ids = json.loads(file_ids_data[0])
        except json.JSONDecodeError:
            return render_template('error.html', error_message='分享数据格式错误'), 404
        
        # 获取文件详情
        placeholders = ','.join(['?'] * len(file_ids))
        cursor.execute(f'''
            SELECT id, title, content, file_path, created_at
            FROM content
            WHERE id IN ({placeholders}) AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', file_ids + [user_id])
        
        files = cursor.fetchall()
        
        # 获取分享者信息
        cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
        owner = cursor.fetchone()
        owner_name = owner[0] if owner else '未知用户'
        
        file_list = []
        for file_data in files:
            file_list.append({
                'id': file_data[0],
                'title': file_data[1],
                'content': file_data[2],
                'file_path': file_data[3],
                'created_at': file_data[4]
            })
        
        return render_template('shared_files.html',
                             share_id=share_id,
                             owner_name=owner_name,
                             files=file_list)
        
    except Exception as e:
        print(f"获取分享文件错误: {e}")
        return render_template('error.html', error_message='获取分享文件失败'), 500
    finally:
        conn.close()

# 自定义看板API
@app.route('/api/custom-boards', methods=['GET'])
def get_custom_boards():
    """获取用户的自定义看板列表"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            SELECT id, name, rules_json, created_at
            FROM custom_boards
            WHERE user_id = ?
            ORDER BY created_at DESC
        ''', (session['user_id'],))
        
        boards = cursor.fetchall()
        
        board_list = []
        for board in boards:
            # 添加描述字段（从rules_json中提取或设为空）
            rules = {}
            try:
                rules = json.loads(board[2]) if board[2] else {}
            except json.JSONDecodeError:
                rules = {}
            
            board_list.append({
                'id': board[0],
                'name': board[1],
                'rules_json': board[2],
                'description': rules.get('description', ''),
                'created_at': board[3]
            })
        
        return jsonify({'success': True, 'boards': board_list})
        
    except Exception as e:
        print(f"获取自定义看板失败: {e}")
        return jsonify({'error': '获取失败'}), 500
    finally:
        conn.close()

@app.route('/api/custom-boards', methods=['POST'])
def create_custom_board():
    """创建新的自定义看板"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    name = data.get('name', '').strip()
    description = data.get('description', '').strip()
    rules_json = data.get('rules_json', '{}')
    
    if not name:
        return jsonify({'error': '看板名称不能为空'}), 400
    
    # 验证rules_json格式
    try:
        rules = json.loads(rules_json)
        # 添加描述到规则中
        rules['description'] = description
        rules_json = json.dumps(rules, ensure_ascii=False)
    except json.JSONDecodeError:
        return jsonify({'error': '规则格式错误'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 检查名称是否重复
        cursor.execute('''
            SELECT id FROM custom_boards
            WHERE user_id = ? AND name = ?
        ''', (session['user_id'], name))
        
        if cursor.fetchone():
            return jsonify({'error': '看板名称已存在'}), 400
        
        # 创建新看板
        cursor.execute('''
            INSERT INTO custom_boards (user_id, name, rules_json)
            VALUES (?, ?, ?)
        ''', (session['user_id'], name, rules_json))
        
        conn.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
        
    except Exception as e:
        print(f"创建自定义看板失败: {e}")
        return jsonify({'error': '创建失败'}), 500
    finally:
        conn.close()

@app.route('/api/custom-boards/<int:board_id>', methods=['PUT'])
def update_custom_board(board_id):
    """更新自定义看板"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    name = data.get('name', '').strip()
    description = data.get('description', '').strip()
    rules_json = data.get('rules_json', '{}')
    
    if not name:
        return jsonify({'error': '看板名称不能为空'}), 400
    
    # 验证rules_json格式
    try:
        rules = json.loads(rules_json)
        # 添加描述到规则中
        rules['description'] = description
        rules_json = json.dumps(rules, ensure_ascii=False)
    except json.JSONDecodeError:
        return jsonify({'error': '规则格式错误'}), 400
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 检查看板是否存在且属于当前用户
        cursor.execute('''
            SELECT id FROM custom_boards
            WHERE id = ? AND user_id = ?
        ''', (board_id, session['user_id']))
        
        if not cursor.fetchone():
            return jsonify({'error': '看板不存在或无权限'}), 404
        
        # 检查名称是否与其他看板重复
        cursor.execute('''
            SELECT id FROM custom_boards
            WHERE user_id = ? AND name = ? AND id != ?
        ''', (session['user_id'], name, board_id))
        
        if cursor.fetchone():
            return jsonify({'error': '看板名称已存在'}), 400
        
        # 更新看板
        cursor.execute('''
            UPDATE custom_boards
            SET name = ?, rules_json = ?
            WHERE id = ? AND user_id = ?
        ''', (name, rules_json, board_id, session['user_id']))
        
        conn.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        print(f"更新自定义看板失败: {e}")
        return jsonify({'error': '更新失败'}), 500
    finally:
        conn.close()

@app.route('/api/custom-boards/<int:board_id>', methods=['DELETE'])
def delete_custom_board(board_id):
    """删除自定义看板"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    try:
        # 检查看板是否存在且属于当前用户
        cursor.execute('''
            SELECT name FROM custom_boards
            WHERE id = ? AND user_id = ?
        ''', (board_id, session['user_id']))
        
        board = cursor.fetchone()
        if not board:
            return jsonify({'error': '看板不存在或无权限'}), 404
        
        board_name = board[0]
        
        # 检查是否有内容使用此看板
        cursor.execute('''
            SELECT COUNT(*) FROM content
            WHERE user_id = ? AND category = 'custom' AND sub_category = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (session['user_id'], board_name))
        
        content_count = cursor.fetchone()[0]
        
        # 删除看板
        cursor.execute('''
            DELETE FROM custom_boards
            WHERE id = ? AND user_id = ?
        ''', (board_id, session['user_id']))
        
        # 如果有内容使用此看板，将它们移动到默认看板
        if content_count > 0:
            cursor.execute('''
                UPDATE content
                SET category = 'default', sub_category = NULL
                WHERE user_id = ? AND category = 'custom' AND sub_category = ?
            ''', (session['user_id'], board_name))
        
        conn.commit()
        
        message = f'看板删除成功'
        if content_count > 0:
            message += f'，{content_count}个内容已移动到默认看板'
        
        return jsonify({'success': True, 'message': message})
        
    except Exception as e:
        print(f"删除自定义看板失败: {e}")
        return jsonify({'error': '删除失败'}), 500
    finally:
        conn.close()

@app.route('/api/chat/history', methods=['POST'])
def get_chat_history():
    """获取指定时间段的聊天历史记录"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据为空'}), 400
    
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    
    if not start_time or not end_time:
        return jsonify({'error': '开始时间和结束时间不能为空'}), 400
    
    try:
        # 验证时间格式
        start_datetime = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
        end_datetime = datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
        
        if start_datetime > end_datetime:
            return jsonify({'error': '开始时间不能晚于结束时间'}), 400
        
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        # 查询指定时间段的对话记录
        # 从conversations表中查询
        cursor.execute('''
            SELECT 
                id,
                message,
                response,
                created_at
            FROM conversations 
            WHERE user_id = ? 
                AND created_at >= ? 
                AND created_at <= ?
                AND (message IS NOT NULL OR response IS NOT NULL)
            ORDER BY created_at ASC
        ''', (session['user_id'], start_time, end_time))
        
        conversations = cursor.fetchall()
        
        # 格式化返回数据
        conversation_list = []
        for conv in conversations:
            conversation_list.append({
                'id': conv[0],
                'user_message': conv[1],
                'ai_response': conv[2],
                'created_at': conv[3]
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'conversations': conversation_list,
            'count': len(conversation_list),
            'time_range': {
                'start': start_time,
                'end': end_time
            }
        })
        
    except ValueError as e:
        return jsonify({'error': f'时间格式错误: {str(e)}'}), 400
    except sqlite3.Error as e:
        return jsonify({'error': f'数据库查询失败: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'查询失败: {str(e)}'}), 500

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=8888)
