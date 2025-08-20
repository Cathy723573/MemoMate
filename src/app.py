import os
import json
import sqlite3
import requests
import time
from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import uuid


app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# 数据库路径配置
DB_PATH = os.path.join('src', 'data', 'memomate.db')

# 确保上传目录存在
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# 确保数据库目录存在
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# 数据库连接函数
def get_db_connection():
    """获取数据库连接"""
    return sqlite3.connect(DB_PATH)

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

# 统一时间解析逻辑
def calculate_relative_date_unified(content, base_date=None):
    """
    统一的相对时间计算逻辑
    
    Args:
        content (str): 包含时间表达的内容
        base_date (datetime, optional): 基准日期，默认为当前日期
    
    Returns:
        str: YYYY-MM-DD格式的日期字符串，如果无法解析则返回None
    """
    if base_date is None:
        base_date = datetime.now()
    
    content_lower = content.lower()
    
    # 找到本周一（作为计算基准）
    days_since_monday = base_date.weekday()  # 0=周一, 1=周二, ..., 6=周日
    this_monday = base_date - timedelta(days=days_since_monday)
    
    # 重要：匹配顺序很关键！必须先匹配更具体的表达（如"下下周二"），再匹配一般的（如"下周二"）
    
    # 下下下周时间（跳过两个完整周） - 最具体，最先匹配
    if '下下下周一' in content_lower:
        return (this_monday + timedelta(days=21)).strftime('%Y-%m-%d')
    elif '下下下周二' in content_lower:
        return (this_monday + timedelta(days=22)).strftime('%Y-%m-%d')
    elif '下下下周三' in content_lower:
        return (this_monday + timedelta(days=23)).strftime('%Y-%m-%d')
    elif '下下下周四' in content_lower:
        return (this_monday + timedelta(days=24)).strftime('%Y-%m-%d')
    elif '下下下周五' in content_lower:
        return (this_monday + timedelta(days=25)).strftime('%Y-%m-%d')
    elif '下下下周六' in content_lower:
        return (this_monday + timedelta(days=26)).strftime('%Y-%m-%d')
    elif '下下下周日' in content_lower or '下下下周天' in content_lower:
        return (this_monday + timedelta(days=27)).strftime('%Y-%m-%d')
    elif '下下下周' in content_lower:
        return (this_monday + timedelta(days=21)).strftime('%Y-%m-%d')
    
    # 下下周时间（跳过下周，到再下一周） - 次具体
    elif '下下周一' in content_lower:
        return (this_monday + timedelta(days=14)).strftime('%Y-%m-%d')
    elif '下下周二' in content_lower:
        return (this_monday + timedelta(days=15)).strftime('%Y-%m-%d')
    elif '下下周三' in content_lower:
        return (this_monday + timedelta(days=16)).strftime('%Y-%m-%d')
    elif '下下周四' in content_lower:
        return (this_monday + timedelta(days=17)).strftime('%Y-%m-%d')
    elif '下下周五' in content_lower:
        return (this_monday + timedelta(days=18)).strftime('%Y-%m-%d')
    elif '下下周六' in content_lower:
        return (this_monday + timedelta(days=19)).strftime('%Y-%m-%d')
    elif '下下周日' in content_lower or '下下周天' in content_lower:
        return (this_monday + timedelta(days=20)).strftime('%Y-%m-%d')
    elif '下下周' in content_lower:
        return (this_monday + timedelta(days=14)).strftime('%Y-%m-%d')
    
    # 基本时间表达
    elif '今天' in content_lower:
        return base_date.strftime('%Y-%m-%d')
    elif '明天' in content_lower:
        return (base_date + timedelta(days=1)).strftime('%Y-%m-%d')
    elif '后天' in content_lower:
        return (base_date + timedelta(days=2)).strftime('%Y-%m-%d')
    
    # 本周时间
    elif '本周一' in content_lower or '这周一' in content_lower:
        return this_monday.strftime('%Y-%m-%d')
    elif '本周二' in content_lower or '这周二' in content_lower:
        return (this_monday + timedelta(days=1)).strftime('%Y-%m-%d')
    elif '本周三' in content_lower or '这周三' in content_lower:
        return (this_monday + timedelta(days=2)).strftime('%Y-%m-%d')
    elif '本周四' in content_lower or '这周四' in content_lower:
        return (this_monday + timedelta(days=3)).strftime('%Y-%m-%d')
    elif '本周五' in content_lower or '这周五' in content_lower:
        return (this_monday + timedelta(days=4)).strftime('%Y-%m-%d')
    elif '本周六' in content_lower or '这周六' in content_lower:
        return (this_monday + timedelta(days=5)).strftime('%Y-%m-%d')
    elif '本周日' in content_lower or '这周日' in content_lower or '本周天' in content_lower:
        return (this_monday + timedelta(days=6)).strftime('%Y-%m-%d')
    
    # 下周时间（下一个完整周）- 最一般的
    elif '下周一' in content_lower or '下个周一' in content_lower:
        return (this_monday + timedelta(days=7)).strftime('%Y-%m-%d')
    elif '下周二' in content_lower or '下个周二' in content_lower:
        return (this_monday + timedelta(days=8)).strftime('%Y-%m-%d')
    elif '下周三' in content_lower or '下个周三' in content_lower:
        return (this_monday + timedelta(days=9)).strftime('%Y-%m-%d')
    elif '下周四' in content_lower or '下个周四' in content_lower:
        return (this_monday + timedelta(days=10)).strftime('%Y-%m-%d')
    elif '下周五' in content_lower or '下个周五' in content_lower:
        return (this_monday + timedelta(days=11)).strftime('%Y-%m-%d')
    elif '下周六' in content_lower or '下个周六' in content_lower:
        return (this_monday + timedelta(days=12)).strftime('%Y-%m-%d')
    elif '下周日' in content_lower or '下个周日' in content_lower or '下周天' in content_lower:
        return (this_monday + timedelta(days=13)).strftime('%Y-%m-%d')
    elif '下周' in content_lower:
        return (this_monday + timedelta(days=7)).strftime('%Y-%m-%d')
    
    # 今天，明天，后天等
    elif '今天' in content_lower:
        return base_date.strftime('%Y-%m-%d')
    elif '明天' in content_lower:
        return (base_date + timedelta(days=1)).strftime('%Y-%m-%d')
    elif '后天' in content_lower:
        return (base_date + timedelta(days=2)).strftime('%Y-%m-%d')
    elif '大后天' in content_lower:
        return (base_date + timedelta(days=3)).strftime('%Y-%m-%d')
    
    # 处理直接的"周X"表达（指本周的某一天）
    # 但要确保不与"下周X"、"本周X"等更具体的表达冲突
    weekday_map = {
        '周一': 0, '周二': 1, '周三': 2, '周四': 3, '周五': 4, '周六': 5, '周日': 6, '周天': 6
    }
    
    for weekday_name, weekday_num in weekday_map.items():
        if weekday_name in content_lower:
            # 检查是否有更具体的修饰词，如果有则跳过
            if any(modifier in content_lower for modifier in ['下周', '下下周', '下下下周', '本周', '这周', '上周']):
                continue
                
            # 计算本周该天的日期
            target_date = this_monday + timedelta(days=weekday_num)
            
            # 如果该天已经过去，且没有其他时间修饰词，则指向下周的这一天
            if target_date < base_date and not any(word in content_lower for word in ['昨天', '前天', '上周']):
                target_date = target_date + timedelta(days=7)
            
            return target_date.strftime('%Y-%m-%d')
    
    return None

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
    conn = get_db_connection()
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
            text_model TEXT DEFAULT 'qwen/qwen3-235b-a22b-07-25',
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
    conn = get_db_connection()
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
            'text_model': config[4] or 'qwen/qwen3-235b-a22b-07-25',
            'image_model': config[5] or 'wan2.2-t2i-flash',
            'backup_keys': backup_keys
        }
    
    # 默认配置，包含备用keys
    return {
        'api_provider': 'openrouter',
        'api_key': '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',
        'text_model': 'qwen/qwen3-235b-a22b-07-25',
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

# 智能文本预处理函数
def preprocess_user_input(content):
    """
    对用户输入进行智能预处理，标准化时间表达方式
    例如：
    "周一上午九点半吃饭" -> "周一上午9:30吃饭"
    "周二10.37开会" -> "周二10:37开会"
    """
    import re
    
    # 中文数字映射表
    chinese_numbers = {
        '零': '0', '一': '1', '二': '2', '三': '3', '四': '4', '五': '5',
        '六': '6', '七': '7', '八': '8', '九': '9', '十': '10',
        '十一': '11', '十二': '12', '十三': '13', '十四': '14', '十五': '15',
        '十六': '16', '十七': '17', '十八': '18', '十九': '19', '二十': '20',
        '二十一': '21', '二十二': '22', '二十三': '23'
    }
    
    processed_content = content
    
    # 1. 处理中文数字时间表达 - 优先处理较长的匹配
    time_patterns = [
        # 中文数字 + 点半
        (r'(零|一|二|三|四|五|六|七|八|九|十|十一|十二|十三|十四|十五|十六|十七|十八|十九|二十|二十一|二十二|二十三)点半', 
         lambda m: f"{chinese_numbers[m.group(1)]}:30"),
        
        # 中文数字 + 点
        (r'(零|一|二|三|四|五|六|七|八|九|十|十一|十二|十三|十四|十五|十六|十七|十八|十九|二十|二十一|二十二|二十三)点',
         lambda m: f"{chinese_numbers[m.group(1)]}:00"),
         
        # 十几点的特殊处理
        (r'十([一二三四五六七八九])点半', lambda m: f"1{chinese_numbers[m.group(1)]}:30"),
        (r'十([一二三四五六七八九])点', lambda m: f"1{chinese_numbers[m.group(1)]}:00"),
    ]
    
    for pattern, replacement in time_patterns:
        processed_content = re.sub(pattern, replacement, processed_content)
    
    # 2. 标准化数字时间格式
    # 10.37 -> 10:37
    processed_content = re.sub(r'(\d{1,2})\.(\d{2})', r'\1:\2', processed_content)
    
    # 3. 处理阿拉伯数字时间表达 - 优先处理更具体的模式
    # 先处理"几点几分"格式（更具体）
    processed_content = re.sub(r'(\d{1,2})点(\d{1,2})分', r'\1:\2', processed_content)
    # 再处理"几点半"
    processed_content = re.sub(r'(\d{1,2})点半', r'\1:30', processed_content)
    # 最后处理"几点"（最一般）
    processed_content = re.sub(r'(\d{1,2})点', r'\1:00', processed_content)
    
    # 5. 处理时间范围中的小数点
    # 14.30-16.00 -> 14:30-16:00
    processed_content = re.sub(r'(\d{1,2})\.(\d{2})-(\d{1,2})\.(\d{2})', r'\1:\2-\3:\4', processed_content)
    
    # 6. 确保时间格式为两位数分钟
    def format_time(match):
        hour = match.group(1)
        minute = match.group(2)
        return f"{hour}:{minute.zfill(2)}"
    
    processed_content = re.sub(r'(\d{1,2}):(\d{1,2})', format_time, processed_content)
    
    # 静默处理，不输出优化信息
    # if processed_content != content:
    #     print(f"文本预处理: '{content}' -> '{processed_content}'")
    
    return processed_content

# 测试文本预处理的API端点
@app.route('/api/test-preprocess', methods=['POST'])
def test_preprocess():
    """测试文本预处理功能的API"""
    data = request.get_json()
    if not data or 'content' not in data:
        return jsonify({'error': '缺少content参数'}), 400
    
    original_content = data['content']
    processed_content = preprocess_user_input(original_content)
    
    return jsonify({
        'original': original_content,
        'processed': processed_content,
        'changed': original_content != processed_content,
        'examples': [
            {'input': '周一上午九点半吃饭', 'expected': '周一上午9:30吃饭'},
            {'input': '周二10.37开会', 'expected': '周二10:37开会'},
            {'input': '明天下午三点半面试', 'expected': '明天下午3:30面试'},
            {'input': '下周五14.30-16.00培训', 'expected': '下周五14:30-16:00培训'}
        ]
    })

# AI内容分类（增强版，支持自动备用API切换）
def classify_content(content, config):
    # 🚀 智能预处理用户输入
    processed_content = preprocess_user_input(content)
    
    if not config['api_key']:
        return classify_content_local(processed_content)
    
    # 尝试主API
    result = try_classify_with_api(processed_content, config['api_provider'], config['api_key'], config['text_model'])
    if result:
        return result
    
    # 主API失败，尝试备用APIs
    backup_keys = config.get('backup_keys', {})
    
    # 如果主API是openrouter，尝试dashscope备用
    if config['api_provider'] == 'openrouter' and 'dashscope' in backup_keys:
        print("OpenRouter API失败，尝试阿里云百炼备用API...")
        for backup_key in backup_keys['dashscope']:
            result = try_classify_with_api(processed_content, 'dashscope', backup_key, 'qwen-plus')
            if result:
                print(f"使用阿里云百炼备用API成功")
                return result
    
    # 如果主API是dashscope，且有openrouter备用
    elif config['api_provider'] == 'dashscope' and 'openrouter' in backup_keys:
        print("阿里云百炼API失败，尝试OpenRouter备用API...")
        for backup_key in backup_keys['openrouter']:
            result = try_classify_with_api(processed_content, 'openrouter', backup_key, 'qwen/qwen3-235b-a22b-07-25')
            if result:
                print(f"使用OpenRouter备用API成功")
                return result
    
    # 所有API都失败，使用本地分类
    print("所有API均失败，使用本地分类机制")
    return classify_content_local(processed_content)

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
1. todo(待办) - 需要完成的任务、工作项、行动项、会议、安排、提醒、考试等
   关键词：需要、要做、完成、任务、工作、办理、处理、解决、准备、联系、购买、学习、今天、明天、下周、月底、会议、活动、安排、提醒、日程、时间、点、分、小时、上午、下午、晚上、考试、测试、评估、面试、培训、课程、复习、预习、作业、项目、计划、目标
   
2. inspiration(备忘录) - 想法、创意、笔记、备忘、随想以及其他不明确分类的内容
   关键词：想法、创意、点子、灵感、想到、记住、备忘、笔记、随想、感悟、思考
   
3. links(链接) - 网址、链接、在线资源
   关键词：http、www、.com、.cn、链接、网址、网站、在线、访问
   
4. images(相册) - 图片、照片、截图、视觉内容
   关键词：图片、照片、截图、拍照、相片、图像、画面、视频
   
5. files(文件) - 文档、文件、资料
   关键词：文件、文档、PDF、Word、Excel、PPT、资料、报告、材料
   
6. password(保密) - 密码、账号、安全信息
   关键词：密码、账号、用户名、登录、账户、密钥、安全、凭证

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
- category必须是上述6种之一（没有calendar分类，所有时间相关的内容都归类为todo；没有default分类，不明确的内容归类为inspiration）
- title要简洁明了，体现内容主题
- tags最多3个，提取关键信息
- priority: 1(低) 2(中) 3(高)，优先级判断规则：
  * 高优先级(3): 紧急、重要、急需、马上、立即、今天必须、明天上午、会议、面试、考试、截止日期、deadline、重要项目等
  * 中优先级(2): 本周内、这几天、需要、要做、工作任务、学习、准备、联系、购买、安排等
  * 低优先级(1): 有空时、以后、想要、可能、考虑、有时间、休闲、娱乐等
- due_date和due_time只在有明确时间信息时填写，格式严格按照YYYY-MM-DD和HH:MM
- 如果没有时间信息，due_date和due_time设为null
- 对于相对时间，请严格基于当前日期 {current_date} ({current_weekday}) 计算：
  - "今天" = {current_date}
  - "明天" = 当前日期+1天
  - "后天" = 当前日期+2天
  - "下周一" = 下一个周一的日期（不是简单的+7天）
  - "下周二" = 下一个周二的日期
  - "下周" = 默认指下周一
- 时间点解析原则：
  - 只有在用户明确提到具体时间点时才设置due_time
  - 如果用户只说时间段（如"上午"、"下午"、"晚上"）而没有具体时间点，due_time应为null
  - 明确时间点示例："上午9点"、"下午3点"、"晚上8点"、"11点"、"15:30"
  - 时间段示例（不设置due_time）："上午"、"下午"、"晚上"、"早上"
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
    
    # 🎯 更精确的关键词匹配规则
    # 待办事项：需要明确的行动指向
    todo_keywords = ['需要做', '要做', '完成', '任务', '办理', '处理', '解决', '准备', '联系', '购买', '做', '会议', '活动', '安排', '提醒', '日程', '面试', '培训', '作业', '项目', '计划', '目标']
    
    # 时间相关词汇（强烈暗示待办事项）
    time_todo_keywords = ['今天', '明天', '后天', '下周', '下月', '月底', '周末', '上午', '下午', '晚上', '凌晨', '中午', '点前', '点后', '之前', '之后', '小时后', '分钟后', '点', '点半', '分']
    
    # 学习考试相关（需要更具体的上下文）
    exam_study_keywords = ['考试', '复习', '预习', '学习计划', '考试准备']
    
    # 备忘录：思考、记录、信息类
    inspiration_keywords = ['想法', '创意', '点子', '灵感', '想到', '记住', '备忘', '笔记', '随想', '感悟', '思考', '记录', '代码', '函数', '变量', '算法', '编程', '信息', '内容', '测试', '调试', '检查']
    
    links_keywords = ['http', 'www', '.com', '.cn', '.org', '链接', '网址', '网站', '在线', '访问']
    images_keywords = ['图片', '照片', '截图', '拍照', '相片', '图像', '画面', '视频']
    files_keywords = ['上传文件', '下载文件', '文件管理', '保存文件', '删除文件', '文件夹', '附件', '文档管理', '下载', '上传']
    password_keywords = ['密码', '账号', '用户名', '登录', '账户', '密钥', '安全', '凭证']
    
    # 🔥 更智能的匹配算法
    def calculate_smart_score(keywords, weight=1):
        score = 0
        for keyword in keywords:
            if keyword in content_lower:
                score += weight
        return score
    
    # 特殊检测：代码内容
    code_indicators = ['function', 'def ', 'import ', 'class ', 'var ', 'let ', 'const ', 'if (', 'for (', 'while (', '{', '}', '[]', 'generate_', 'ppt_', 'ss =', 'function(', '=>', 'console.log', 'print(']
    is_code = sum(1 for indicator in code_indicators if indicator in content) >= 3
    
    # 特殊检测：只包含技术词汇但不是文件操作
    tech_words_only = any(word in content_lower for word in ['ppt', 'excel', 'word', 'pdf']) and not any(word in content_lower for word in ['上传', '下载', '保存', '文件夹', '附件'])
    
    # 特殊检测：简单测试/信息类内容
    is_simple_info = any(pattern in content_lower for pattern in ['测试', '信息', '内容', '数据', '记录']) and len(content) < 20
    
    # 计算各类别分数
    scores = {
        'todo': calculate_smart_score(todo_keywords, 2) + calculate_smart_score(time_todo_keywords, 3) + calculate_smart_score(exam_study_keywords, 1.5),
        'inspiration': calculate_smart_score(inspiration_keywords, 1),
        'links': calculate_smart_score(links_keywords, 3),
        'images': calculate_smart_score(images_keywords, 3),
        'files': calculate_smart_score(files_keywords, 3),
        'password': calculate_smart_score(password_keywords, 3)
    }
    
    # 如果检测到代码内容、技术词汇或简单信息，强制归类到inspiration
    if is_code or tech_words_only or is_simple_info:
        best_category = 'inspiration'
    else:
        # 找到最高分的分类，但需要足够的置信度
        max_score = max(scores.values())
        if max_score >= 2:  # 提高阈值，避免误分类
            best_category = max(scores, key=scores.get)
        else:
            best_category = 'inspiration'  # 默认为备忘录
    
    # 生成简单标签
    tags = []
    if best_category == 'todo':
        if any(keyword in content_lower for keyword in ['重要', '紧急', '急']):
            tags.append('紧急')
        if any(keyword in content_lower for keyword in ['工作', '项目']):
            tags.append('工作')
    
    # 本地时间解析（使用统一逻辑）
    due_date = None
    due_time = None
    
    if best_category == 'todo':
        # 使用统一的时间解析逻辑
        due_date = calculate_relative_date_unified(content)
        
        # 如果只说了时间但没有明确日期，默认设置为今天
        if due_date is None and any(keyword in content_lower for keyword in ['点', '点半', '分', '上午', '下午', '晚上', '凌晨', '中午']):
            due_date = datetime.now().strftime('%Y-%m-%d')
        
        # 中文数字转换功能
        def convert_chinese_number(text):
            """将中文数字转换为阿拉伯数字"""
            chinese_nums = {
                '零': '0', '一': '1', '二': '2', '三': '3', '四': '4', '五': '5',
                '六': '6', '七': '7', '八': '8', '九': '9', '十': '10',
                '十一': '11', '十二': '12'
            }
            
            # 首先尝试直接替换
            for chinese, arabic in chinese_nums.items():
                text = text.replace(chinese, arabic)
                
            return text
        
        # 解析时间点 - 改进版本，支持更灵活的时间表达和中文数字
        import re
        
        # 预处理：转换中文数字
        content_converted = convert_chinese_number(content)
        content_lower_converted = content_converted.lower()
        
        time_patterns = [
            # 明确的时间点表达 - 只匹配有具体数字的情况
            (r'上午.*?(\d{1,2})点半', 'morning_half'),
            (r'下午.*?(\d{1,2})点半', 'afternoon_half'),
            (r'晚上.*?(\d{1,2})点半', 'evening_half'),
            (r'凌晨.*?(\d{1,2})点半', 'early_morning_half'),
            (r'中午.*?(\d{1,2})点半', 'noon_half'),
            (r'上午.*?(\d{1,2})[:点](\d{1,2})', 'morning'),  # 必须有具体时间点
            (r'下午.*?(\d{1,2})[:点](\d{1,2})', 'afternoon'),
            (r'晚上.*?(\d{1,2})[:点](\d{1,2})', 'evening'),
            (r'凌晨.*?(\d{1,2})[:点](\d{1,2})', 'early_morning'),
            (r'中午.*?(\d{1,2})[:点](\d{1,2})', 'noon'),
            (r'上午.*?(\d{1,2})点(?!半)', 'morning_hour'),  # 只匹配X点，但不是X点半
            (r'下午.*?(\d{1,2})点(?!半)', 'afternoon_hour'),
            (r'晚上.*?(\d{1,2})点(?!半)', 'evening_hour'),
            (r'凌晨.*?(\d{1,2})点(?!半)', 'early_morning_hour'),
            (r'中午.*?(\d{1,2})点(?!半)', 'noon_hour'),
            # 24小时制时间
            (r'(\d{1,2}):(\d{2})', 'exact'),
            # 数字+点的形式，需要根据上下文判断
            (r'(\d{1,2})点(?:(\d{1,2})分?)?', 'context_dependent')
        ]
        
        for pattern, time_type in time_patterns:
            matches = re.findall(pattern, content_lower_converted)
            if matches:
                match = matches[0]
                
                if time_type == 'morning_half':
                    # 上午X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 上午12点半是凌晨0点半
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'morning':
                    # 上午时间（小时:分钟格式）
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:  # 上午12点是午夜
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'morning_hour':
                    # 上午X点（只有小时，没有分钟）
                    hour = int(match)
                    minute = 0
                    if hour == 12:  # 上午12点是午夜
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'afternoon_half':
                    # 下午X点半
                    hour = int(match)
                    minute = 30
                    if hour < 12:  # 下午1-11点半需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'afternoon':
                    # 下午时间（小时:分钟格式）
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour < 12:  # 下午1-11点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'afternoon_hour':
                    # 下午X点（只有小时，没有分钟）
                    hour = int(match)
                    minute = 0
                    if hour < 12:  # 下午1-11点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'evening_half':
                    # 晚上X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 晚上12点半是午夜0点半，不是中午12点半
                        hour = 0
                    elif hour < 12:  # 晚上1-11点半需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'evening':
                    # 晚上时间（小时:分钟格式）
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:  # 晚上12点是午夜，不是中午
                        hour = 0
                    elif hour < 12:  # 晚上1-11点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'evening_hour':
                    # 晚上X点（只有小时，没有分钟）
                    hour = int(match)
                    minute = 0
                    if hour == 12:  # 晚上12点是午夜
                        hour = 0
                    elif hour < 12:  # 晚上1-11点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'early_morning_half':
                    # 凌晨X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 凌晨12点半是午夜0点半
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'early_morning':
                    # 凌晨时间（小时:分钟格式）
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:  # 凌晨12点是午夜
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'early_morning_hour':
                    # 凌晨X点（只有小时，没有分钟）
                    hour = int(match)
                    minute = 0
                    if hour == 12:  # 凌晨12点是午夜
                        hour = 0
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'noon_half':
                    # 中午X点半
                    hour = int(match)
                    minute = 30
                    if hour != 12:  # 中午非12点半需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'noon':
                    # 中午时间（小时:分钟格式）
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour != 12:  # 中午非12点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'noon_hour':
                    # 中午X点（只有小时，没有分钟）
                    hour = int(match)
                    minute = 0
                    if hour != 12:  # 中午非12点需要+12
                        hour += 12
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'exact':
                    # 24小时制精确时间
                    hour = int(match[0])
                    minute = int(match[1])
                    if hour > 23:
                        hour = 23
                    if minute > 59:
                        minute = 59
                    due_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'context_dependent':
                    # 根据上下文判断时间
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    
                    # 智能判断：
                    if hour >= 1 and hour <= 6:
                        # 1-6点，可能是凌晨
                        if '凌晨' in content_lower or '早上' in content_lower:
                            pass  # 保持原值
                        else:
                            # 默认认为是下午/晚上
                            hour += 12 if hour != 12 else 0
                    elif hour >= 7 and hour <= 11:
                        # 7-11点，根据语境判断
                        if '晚上' in content_lower or '下午' in content_lower:
                            hour += 12
                        # 否则默认是上午
                    elif hour == 12:
                        # 12点，根据语境判断
                        if '晚上' in content_lower:
                            hour = 0  # 晚上12点是午夜
                        elif '中午' in content_lower:
                            pass  # 保持12
                        # 否则默认是中午12点
                    elif hour >= 13 and hour <= 23:
                        # 13-23点，已经是24小时制
                        pass
                    else:
                        # 其他情况，保持原值
                        pass
                        
                    due_time = f"{hour:02d}:{minute:02d}"
                
                # 找到时间就跳出循环
                break
    
    # 智能优先级判断
    priority = 1  # 默认低优先级
    if best_category == 'todo':
        # 高优先级关键词
        high_priority_keywords = ['紧急', '重要', '急需', '马上', '立即', '今天必须', '明天上午', '会议', '面试', '考试', '截止', 'deadline', '重要项目']
        # 中优先级关键词  
        medium_priority_keywords = ['本周内', '这几天', '需要', '要做', '工作任务', '学习', '准备', '联系', '购买', '安排', '今天', '明天']
        # 低优先级关键词
        low_priority_keywords = ['有空时', '以后', '想要', '可能', '考虑', '有时间', '休闲', '娱乐']
        
        # 优先级判断（按优先级从高到低检查）
        if any(keyword in content_lower for keyword in high_priority_keywords):
            priority = 3
        elif any(keyword in content_lower for keyword in medium_priority_keywords):
            priority = 2
        elif any(keyword in content_lower for keyword in low_priority_keywords):
            priority = 1
        else:
            # 默认根据时间紧迫性判断
            if any(keyword in content_lower for keyword in ['今天', '明天']):
                priority = 2
            else:
                priority = 1
    
    return {
        'category': best_category,
        'title': content[:20],
        'tags': tags,
        'priority': priority,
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
        
        conn = get_db_connection()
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
        
        # 使用更安全的数据库连接方式，避免锁定问题
        conn = get_db_connection()
        conn.execute('PRAGMA journal_mode=WAL')  # 使用WAL模式减少锁定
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
            
            print(f"✅ 用户注册成功: ID={user_id}, 用户名={username}")
            
            session['user_id'] = user_id
            session['username'] = username
            session['user_role'] = 'user'  # 新用户默认为普通用户
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('register.html', error='用户名已存在')
        except Exception as e:
            conn.rollback()
            conn.close()
            print(f"❌ 用户注册失败: {e}")
            return render_template('register.html', error='注册失败，请重试')
    
    return render_template('register.html')

@app.route('/admin/fix-database', methods=['POST'])
def admin_fix_database():
    """管理员功能：修复数据库问题"""
    try:
        import os
        import time
        
        # 检查数据库文件是否存在
        if not os.path.exists(DB_PATH):
            return jsonify({'error': '数据库文件不存在'}), 500
        
        # 检查数据库文件权限
        if not os.access(DB_PATH, os.R_OK | os.W_OK):
            return jsonify({'error': '数据库文件权限不足'}), 500
        
        # 尝试连接数据库
        try:
            conn = get_db_connection()
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA wal_checkpoint')  # 清理WAL文件
            conn.execute('PRAGMA optimize')       # 优化数据库
            
            cursor = conn.cursor()
            
            # 修复sub_category数据不一致问题
            # 将 sub_category='默认' 改为空字符串
            cursor.execute("UPDATE content SET sub_category = '' WHERE sub_category = '默认'")
            fixed_count = cursor.rowcount
            
            # 测试基本操作
            cursor.execute('SELECT COUNT(*) FROM users')
            user_count = cursor.fetchone()[0]
            
            # 检查待办事项数量
            cursor.execute('SELECT COUNT(*) FROM content WHERE category = "todo" AND (is_deleted IS NULL OR is_deleted = 0)')
            todo_count = cursor.fetchone()[0]
            
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True, 
                'message': f'数据库修复成功！用户数: {user_count}, 待办事项: {todo_count}条',
                'fixed_subcategory_count': fixed_count,
                'database_status': 'healthy'
            })
            
        except sqlite3.OperationalError as e:
            return jsonify({
                'error': f'数据库操作错误: {str(e)}',
                'suggestion': '请重启应用程序或检查是否有其他进程占用数据库文件'
            }), 500
            
    except Exception as e:
        return jsonify({'error': f'修复失败: {str(e)}'}), 500

@app.route('/admin/clear-all-data', methods=['POST'])
def admin_clear_all_data():
    """管理员功能：清空所有历史数据（危险操作）"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    # 简单的管理员验证（实际应用中应该有更严格的验证）
    if session.get('user_role') != 'admin':
        return jsonify({'error': '权限不足'}), 403
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        current_user_id = session['user_id']
        
        # 保留当前用户，删除其他所有数据
        cursor.execute('DELETE FROM content WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM conversations WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM custom_boards WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM shares WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM comments WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM config WHERE user_id != ?', (current_user_id,))
        cursor.execute('DELETE FROM users WHERE id != ?', (current_user_id,))
        
        conn.commit()
        conn.close()
        
        print(f"🧹 管理员清理完成: 保留用户ID={current_user_id}")
        return jsonify({'success': True, 'message': '所有历史数据已清理'})
        
    except Exception as e:
        print(f"❌ 数据清理失败: {e}")
        return jsonify({'error': f'清理失败: {str(e)}'}), 500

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
            text_model = data.get('text_model', 'qwen/qwen3-235b-a22b-07-25')
            image_model = data.get('image_model', 'wan2.2-t2i-flash')
            backup_keys = data.get('backup_keys', {})
            
            # 验证必需参数
            if not api_key.strip():
                return jsonify({'success': False, 'error': 'API密钥不能为空'}), 400
            
            # 先测试API连接
            if not test_api_connection(api_provider, api_key, text_model):
                return jsonify({'success': False, 'error': '无法连接到指定的API，请检查密钥和配置'}), 400
            
            conn = get_db_connection()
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
    
    # 🚀 智能预处理用户输入
    processed_message = preprocess_user_input(message)
    
    # 获取用户配置
    config = get_user_config(session['user_id'])
    
    # AI分类或强制分类（使用预处理后的内容）
    classification = classify_content(processed_message, config)
    valid_categories = {
        'todo', 'inspiration', 'links', 'images', 'files', 'password', 'custom'
    }
    if forced_category in valid_categories:
        classification['category'] = forced_category

    # 🎯 自定义看板智能匹配逻辑
    # 1. 优先使用前端指定的看板名称（用户在看板界面聊天）
    # 2. 如果没有指定，则根据关键字匹配到相应看板
    if not (forced_category == 'custom' and forced_sub_category):
        try:
            conn_rules = get_db_connection()
            rule_cur = conn_rules.cursor()
            rule_cur.execute('SELECT name, rules_json FROM custom_boards WHERE user_id = ?', (session['user_id'],))
            rows = rule_cur.fetchall()
            conn_rules.close()

            print(f"🔍 检查自定义看板规则: 用户ID={session['user_id']}, 找到{len(rows)}个看板")
            
            for name, rules_json in rows:
                try:
                    rules = json.loads(rules_json) if rules_json else {}
                except json.JSONDecodeError:
                    rules = {}
                keywords = rules.get('keywords', []) if isinstance(rules, dict) else []
                print(f"🔍 检查看板'{name}': 关键字={keywords}")
                
                if any(kw and kw in processed_message for kw in keywords):
                    classification['category'] = 'custom'
                    forced_sub_category = name  # 🔥 重新启用：根据关键字匹配设置看板名称
                    print(f"🎯 匹配到自定义看板规则: 看板名称='{name}', 关键字={keywords}, 内容='{processed_message}'")
                    break
                else:
                    print(f"❌ 看板'{name}'的关键字不匹配: 关键字={keywords}, 内容='{processed_message}'")
        except Exception as e:
            print(f"自定义看板规则匹配失败: {e}")
    
    # 调试信息
    print(f"🔍 AI分类结果: category={classification['category']}, forced_sub_category={forced_sub_category}")
    
    # 确保自定义看板有正确的sub_category
    if classification['category'] == 'custom' and not forced_sub_category:
        print(f"⚠️ 警告: 内容被分类为custom但没有sub_category，尝试从内容中提取看板名称")
        # 尝试从内容中直接匹配看板名称
        try:
            conn_rules = get_db_connection()
            rule_cur = conn_rules.cursor()
            rule_cur.execute('SELECT name FROM custom_boards WHERE user_id = ?', (session['user_id'],))
            board_names = [row[0] for row in rule_cur.fetchall()]
            conn_rules.close()
            
            for board_name in board_names:
                if board_name in processed_message:
                    forced_sub_category = board_name
                    print(f"🎯 从内容中提取到看板名称: {board_name}")
                    break
        except Exception as e:
            print(f"从内容中提取看板名称失败: {e}")
    
    # 保存内容
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 构建插入SQL - 使用统一的时间函数
    current_time = get_current_time_str()
    is_encrypted = True if classification.get('category') == 'password' else False
    # 自定义看板不使用优先级功能
    priority_value = None if classification['category'] == 'custom' else classification.get('priority', 1)
    
    # 调试信息：显示保存前的变量值
    print(f"💾 准备保存内容到数据库:")
    print(f"   - category: {classification['category']}")
    print(f"   - forced_sub_category: {forced_sub_category}")
    print(f"   - content: {processed_message[:50]}...")
    
    cursor.execute('''
        INSERT INTO content (
            user_id, title, content, content_type, category, tags,
            due_date, due_time, priority, is_encrypted, sub_category,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        session['user_id'],
        classification.get('title', processed_message[:20]),
        processed_message,
        'text',
        classification['category'],
        json.dumps(classification.get('tags', [])),
        classification.get('due_date'),
        classification.get('due_time'),
        priority_value,  # 自定义看板使用None，其他看板使用默认值1
        1 if is_encrypted else 0,
        forced_sub_category,
        current_time,
        current_time
    ))
    
    print(f"✅ 内容已保存到数据库，ID: {cursor.lastrowid}")

    content_id = cursor.lastrowid

    # 注释掉自动同步到日历的功能，避免重复内容
    # 用户可以手动选择是否将待办事项添加到日历中
    
    # 生成友好的回复消息
    category_names = {
        'calendar': '日历',
        'todo': '待办事项',
        'inspiration': '备忘录',
        'links': '链接收集',
        'images': '相册',
        'files': '文件收集',
        'password': '保密区',
        'custom': '自定义看板'
    }
    
    # 特殊处理自定义看板显示名称
    if classification['category'] == 'custom' and forced_sub_category:
        category_name = f"自定义看板：{forced_sub_category}"
    else:
        category_name = category_names.get(classification['category'], '备忘录')
    
    # 简洁的回复格式
    response_text = f"已将内容保存到【{category_name}】"
    
    # 保存对话历史（使用原始用户输入）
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
    conn = get_db_connection()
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
        conn = get_db_connection()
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
        elif sub_category == '':
            # 明确指定要查询默认分类（空字符串或NULL）
            base_query += ' AND (sub_category IS NULL OR sub_category = "")'
        # 如果sub_category参数不存在，不添加子分类过滤（显示所有）
        
        # 添加排序 - 待办事项按截止时间排序，其他按创建时间排序
        if category == 'todo':
            # 待办事项按截止时间排序：
            # 1. 有截止日期的优先（按日期升序）
            # 2. 同一天的按时间升序
            # 3. 没有截止日期的排在最后
            # 4. 相同条件下按创建时间降序
            base_query += '''
                ORDER BY 
                    CASE WHEN due_date IS NOT NULL THEN 0 ELSE 1 END,
                    due_date ASC,
                    CASE WHEN due_time IS NOT NULL THEN due_time ELSE 'ZZ:ZZ' END ASC,
                    created_at DESC
            '''
        else:
            # 其他类型保持按创建时间排序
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
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM subcategories WHERE user_id = ? AND category = ? ORDER BY name ASC', (session['user_id'], category))
    rows = cursor.fetchall()
    conn.close()
    return jsonify({'subcategories': [r[0] for r in rows]})

@app.route('/api/categories/<category>/subcategories')
def get_category_subcategories(category):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = get_db_connection()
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
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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

@app.route('/api/categories/subcategories', methods=['DELETE'])
def delete_category_subcategory():
    """删除分类及其下的所有内容"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json() or {}
    category = data.get('category', '')
    subcategory = (data.get('subcategory') or '').strip()
    
    if not category or not subcategory:
        return jsonify({'error': '参数不完整'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # 先检查分类是否存在
        cursor.execute('SELECT id FROM subcategories WHERE user_id = ? AND category = ? AND name = ?', 
                      (session['user_id'], category, subcategory))
        subcategory_exists = cursor.fetchone()
        
        if not subcategory_exists:
            conn.close()
            return jsonify({'error': '分类不存在'}), 404
        
        # 查询该分类下有多少内容
        cursor.execute('''
            SELECT COUNT(*) FROM content 
            WHERE user_id = ? AND category = ? AND sub_category = ?
        ''', (session['user_id'], category, subcategory))
        content_count = cursor.fetchone()[0]
        
        # 删除该分类下的所有内容
        cursor.execute('''
            DELETE FROM content 
            WHERE user_id = ? AND category = ? AND sub_category = ?
        ''', (session['user_id'], category, subcategory))
        
        # 删除分类本身
        cursor.execute('''
            DELETE FROM subcategories 
            WHERE user_id = ? AND category = ? AND name = ?
        ''', (session['user_id'], category, subcategory))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True, 
            'message': f'分类"{subcategory}"及其下的{content_count}项内容已删除'
        })
        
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
    conn = get_db_connection()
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
        # 🚀 智能预处理用户输入
        processed_content = preprocess_user_input(content)
        
        # 获取用户配置
        config = get_user_config(session['user_id'])
        
        # 进行AI分类（使用预处理后的内容）
        classification = classify_content(processed_content, config)
        
        # 如果提供了update_id，则更新现有内容的分类信息
        if update_id:
            conn = get_db_connection()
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
            # 检查是否需要创建新内容
            create_calendar_event = data.get('create_calendar_event', False)
            forced_category = data.get('category')
            forced_sub_category = data.get('sub_category')
            due_date = data.get('due_date')
            due_time = data.get('due_time')
            end_time = data.get('end_time')
            priority = data.get('priority', 1)
            is_all_day = data.get('is_all_day', True)
            
            # 如果有强制分类，使用强制分类
            if forced_category:
                classification['category'] = forced_category
            
            # 如果指定了日期时间，使用指定的
            if due_date:
                classification['due_date'] = due_date
            if due_time:
                classification['due_time'] = due_time
            
            # 创建新内容
            conn = get_db_connection()
            cursor = conn.cursor()
            current_time = get_current_time_str()
            
            # 创建主要内容（待办事项）
            print(f"正在创建待办事项: 用户ID={session['user_id']}, 分类={classification['category']}, 子分类={forced_sub_category}, 内容={processed_content[:50]}...")
            cursor.execute('''
                INSERT INTO content (
                    user_id, title, content, content_type, category, tags,
                    due_date, due_time, priority, is_encrypted, sub_category,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                session['user_id'],
                classification.get('title', processed_content[:20]),
                processed_content,
                'text',
                classification['category'],
                json.dumps(classification.get('tags', [])),
                classification.get('due_date'),
                classification.get('due_time'),
                priority,
                0,
                forced_sub_category or '',
                current_time,
                current_time
            ))
            
            content_id = cursor.lastrowid
            print(f"待办事项创建成功，ID: {content_id}")
            
            # 如果需要同时创建日历事件
            if create_calendar_event and classification['category'] == 'todo':
                print(f"正在创建对应的日历事件...")
                cursor.execute('''
                    INSERT INTO content (
                        user_id, title, content, content_type, category, tags,
                        due_date, due_time, priority, is_encrypted, sub_category,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    session['user_id'],
                    classification.get('title', content[:20]),
                    content,
                    'text',
                    'calendar',
                    json.dumps(classification.get('tags', [])),
                    classification.get('due_date'),
                    classification.get('due_time'),
                    priority,
                    0,
                    None,
                    current_time,
                    current_time
                ))
                calendar_id = cursor.lastrowid
                print(f"日历事件创建成功，ID: {calendar_id}")
            else:
                print(f"不创建日历事件: create_calendar_event={create_calendar_event}, category={classification['category']}")
            
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True,
                'content_id': content_id,
                'classification': classification,
                'message': '内容创建成功',
                'debug_info': {
                    'category': classification['category'],
                    'sub_category': forced_sub_category,
                    'create_calendar_event': create_calendar_event,
                    'due_date': classification.get('due_date'),
                    'due_time': classification.get('due_time')
                }
            })
            
    except Exception as e:
        print(f"重新分类失败: {e}")
        return jsonify({'error': f'分类失败: {str(e)}'}), 500

@app.route('/api/ai-time-parse', methods=['POST'])
def ai_time_parse():
    """AI时间解析API - 专门用于解析时间表达"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content = data.get('content', '')
    
    if not content:
        return jsonify({'error': '内容不能为空'}), 400
    
    try:
        # 获取用户配置
        config = get_user_config(session['user_id'])
        
        # 调用AI进行时间解析
        time_result = ai_parse_time_with_api(content, config)
        
        if time_result:
            return jsonify({
                'success': True,
                'result': time_result
            })
        else:
            return jsonify({
                'success': False,
                'error': '时间解析失败，使用默认值'
            })
            
    except Exception as e:
        print(f"AI时间解析失败: {e}")
        return jsonify({
            'success': False,
            'error': f'时间解析失败: {str(e)}'
        }), 500

def ai_parse_time_with_api(content, config):
    """使用AI解析时间信息"""
    if not config['api_key']:
        return None
    
    # 尝试主API
    result = try_time_parse_with_api(content, config['api_provider'], config['api_key'], config['text_model'])
    if result:
        return result
    
    # 主API失败，尝试备用APIs
    backup_keys = config.get('backup_keys', {})
    
    # 如果主API是openrouter，尝试dashscope备用
    if config['api_provider'] == 'openrouter' and 'dashscope' in backup_keys:
        print("OpenRouter API失败，尝试阿里云百炼备用API进行时间解析...")
        for backup_key in backup_keys['dashscope']:
            result = try_time_parse_with_api(content, 'dashscope', backup_key, 'qwen-plus')
            if result:
                print(f"使用阿里云百炼备用API时间解析成功")
                return result
    
    return None

def try_time_parse_with_api(content, api_provider, api_key, text_model):
    """尝试使用指定API进行时间解析"""
    try:
        # 获取当前准确的日期和时间信息
        current_time_info = get_current_time_info()
        current_date = current_time_info['date_only']  # YYYY-MM-DD 格式
        current_time = current_time_info['time_only']  # HH:MM:SS 格式
        current_weekday = current_time_info['weekday_cn']  # 中文星期
        current_formatted = current_time_info['formatted_time']  # 完整格式化时间
        
        system_prompt = f"""你是一个专业的时间解析助手。请根据用户输入的内容，准确解析其中的时间信息。

【重要：当前系统时间信息】
- 当前日期: {current_date} ({current_weekday})
- 当前时间: {current_time}
- 完整时间: {current_formatted}

【中国时间习惯和规则】
1. 一周从周一开始到周日结束（周一=1, 周二=2, ..., 周日=7）
2. "周三"默认指本周三，除非明确说"下周三"
3. "下周三"指的是下一个完整周的周三
4. "下下周二"指的是从当前日期开始，跳过下一周，到再下一周的周二
5. "下下下周"指的是从当前日期开始，跳过两个完整周后的第三周
6. 如果本周三已过，"周三"可能指下周三（需要根据语境判断）

【时间表达解析规则 - 非常重要】
1. "上午X点" = X:00 (如果X=12，则为00:00)
2. "下午X点" = (X+12):00 (如果X=12，则保持12:00)
3. "晚上X点" = (X+12):00 (晚上8点 = 20:00)
4. "凌晨X点" = X:00
5. "中午X点" = 12:00 (中午12点) 或 (X+12):00 (中午1点=13:00)
6. 如果没有明确时间段指示，根据数字大小判断：
   - 1-6点：可能是凌晨或下午，需要语境判断
   - 7-11点：通常是上午，除非有"晚上"等指示
   - 12点：中午12点
   - 13-23点：24小时制，保持原值
7. 如果用户没有指定具体日期，target_date应该是今天的日期

【关键示例】
- "晚上8点狼人杀" → start_time: "20:00", target_date: "{current_date}"
- "下午3点开会" → start_time: "15:00" 
- "上午9点上班" → start_time: "09:00"
- "中午12点吃饭" → start_time: "12:00"
- "凌晨2点睡觉" → start_time: "02:00"

【关键时间计算规则 - 必须严格遵循】
假设今天是2024年8月18日（周一）：
- 本周：8月18日(周一)到8月24日(周日)
- 本周三：8月20日
- 下周：8月25日(周一)到8月31日(周日)  
- 下周三：8月27日 ✅✅✅
- 下下周：9月1日(周一)到9月7日(周日)
- 下下周二：9月2日 ✅✅✅

【用户明确要求】
用户说：今天是8月18日，"下周三看日出"应该是8月27日
这是绝对正确的！必须严格执行：

时间轴：
- 8月18日(周一) ← 今天
- 8月19日(周二)
- 8月20日(周三) ← 本周三
- 8月21日(周四)  
- 8月22日(周五)
- 8月23日(周六)
- 8月24日(周日)
- 8月25日(周一) ← 下周开始
- 8月26日(周二)
- 8月27日(周三) ← 下周三 ✅✅✅

【强制规则 - 不允许错误】
- 今天：2024-08-18 (周一)
- "下周三" = 2024-08-27 (绝对不能是8月20日或8月21日)
- "本周三/这周三" = 2024-08-20
- AI必须100%按照这个逻辑执行

【绝对强制规则 - AI必须严格执行】
当前系统时间：{current_date} ({current_weekday})

如果当前是2024-08-18 (周一)：
- 输入"下周三看日出" → 必须返回 "target_date": "2024-08-27"
- 输入"下周三打麻将" → 必须返回 "target_date": "2024-08-27"  
- 输入"下周三" → 必须返回 "target_date": "2024-08-27"
- 输入"下下周二开会" → 必须返回 "target_date": "2024-09-02"
- 输入"下下周二" → 必须返回 "target_date": "2024-09-02"

警告：如果AI返回2024-08-20、2024-08-21或其他错误日期，这是严重错误！

时间计算公式（强制执行）：
今天是2024-08-18 (周一)
本周：8月18日(周一) 到 8月24日(周日)
下周：8月25日(周一) 到 8月31日(周日)
下下周：9月1日(周一) 到 9月7日(周日)
下周三：8月25日 + 2天 = 8月27日
下下周二：9月1日 + 1天 = 9月2日

AI必须按照这个计算返回正确日期！

输入："周三9:00-11:00会议"  
解析：本周三9:00-11:00（如果本周三未过）

请严格按照以下JSON格式返回结果：
{{
  "target_date": "YYYY-MM-DD",
  "start_time": "HH:MM",
  "end_time": "HH:MM", 
  "is_all_day": true/false,
  "time_description": "解析说明",
  "confidence": 0.95
}}

注意：
- target_date必须是准确的日期，基于当前日期{current_date}计算
- 如果是全天事件，start_time和end_time设为null
- 如果是单个时间点，end_time设为start_time+1小时
- confidence表示解析的置信度(0-1)
- time_description用中文描述解析的逻辑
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
                        'content': f'请解析以下内容中的时间信息：{content}'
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
                return parse_time_result(content_text)
        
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
                        'content': f'请解析以下内容中的时间信息：{content}'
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
                return parse_time_result(content_text)
    
    except Exception as e:
        print(f"AI时间解析API调用失败: {e}")
        return None
    
    return None

def parse_time_result(content_text):
    """解析AI返回的时间解析结果"""
    try:
        # 尝试提取JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', content_text)
        if json_match:
            json_str = json_match.group()
            result = json.loads(json_str)
            return result
        else:
            print(f"无法从AI响应中提取JSON: {content_text}")
            return None
    except json.JSONDecodeError as e:
        print(f"时间解析JSON解析失败: {content_text}")
        return None

@app.route('/api/debug-database', methods=['GET'])
def debug_database():
    """调试数据库状态 - 查看当前用户的所有内容"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 获取当前用户的所有内容
        cursor.execute('''
            SELECT id, title, content, category, sub_category, due_date, due_time, 
                   is_deleted, created_at, updated_at
            FROM content 
            WHERE user_id = ?
            ORDER BY created_at DESC
        ''', (session['user_id'],))
        
        all_content = cursor.fetchall()
        
        # 按分类统计
        cursor.execute('''
            SELECT category, COUNT(*) as count
            FROM content 
            WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
            GROUP BY category
        ''', (session['user_id'],))
        
        category_stats = cursor.fetchall()
        
        # 获取最近的5个待办事项
        cursor.execute('''
            SELECT id, title, content, sub_category, due_date, due_time, created_at
            FROM content 
            WHERE user_id = ? AND category = 'todo' AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY created_at DESC
            LIMIT 5
        ''', (session['user_id'],))
        
        recent_todos = cursor.fetchall()
        
        conn.close()
        
        return jsonify({
            'user_id': session['user_id'],
            'total_content_count': len(all_content),
            'category_stats': [{'category': row[0], 'count': row[1]} for row in category_stats],
            'recent_todos': [
                {
                    'id': row[0],
                    'title': row[1],
                    'content': row[2][:100] + '...' if len(row[2] or '') > 100 else row[2],
                    'sub_category': row[3],
                    'due_date': row[4],
                    'due_time': row[5],
                    'created_at': row[6]
                } for row in recent_todos
            ],
            'all_content_preview': [
                {
                    'id': row[0],
                    'title': row[1],
                    'content': (row[2][:50] + '...' if len(row[2] or '') > 50 else row[2]),
                    'category': row[3],
                    'sub_category': row[4],
                    'due_date': row[5],
                    'due_time': row[6],
                    'is_deleted': row[7],
                    'created_at': row[8]
                } for row in all_content[:20]  # 只显示最近20条
            ]
        })
        
    except Exception as e:
        return jsonify({
            'error': f'数据库调试失败: {str(e)}'
        }), 500

@app.route('/api/test-time-parse', methods=['POST'])
def test_time_parse():
    """测试AI时间解析功能"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401

@app.route('/api/public-test-time-parse', methods=['POST'])
def public_test_time_parse():
    """公开的时间解析测试端点（无需登录）"""
    
    data = request.get_json()
    content = data.get('content', '')
    
    if not content:
        return jsonify({'error': '内容不能为空'}), 400
    
    try:
        # 获取当前时间信息
        current_time_info = get_current_time_info()
        
        # 使用统一的本地时间解析逻辑
        parsed_date = calculate_relative_date_unified(content)
        
        # 如果没有解析到日期，默认使用今天
        if not parsed_date:
            parsed_date = current_time_info['date_only']
        
        # 中文数字转换功能
        def convert_chinese_number(text):
            """将中文数字转换为阿拉伯数字"""
            chinese_nums = {
                '零': '0', '一': '1', '二': '2', '三': '3', '四': '4', '五': '5',
                '六': '6', '七': '7', '八': '8', '九': '9', '十': '10',
                '十一': '11', '十二': '12'
            }
            
            # 首先尝试直接替换
            for chinese, arabic in chinese_nums.items():
                text = text.replace(chinese, arabic)
                
            return text
        
        # 解析时间点
        import re
        parsed_time = None
        
        # 预处理：转换中文数字
        content_converted = convert_chinese_number(content)
        content_lower = content_converted.lower()
        
        time_patterns = [
            # 明确的时间段指示 - 支持"点半"表达
            (r'上午.*?(\d{1,2})点半', 'morning_half'),
            (r'下午.*?(\d{1,2})点半', 'afternoon_half'),
            (r'晚上.*?(\d{1,2})点半', 'evening_half'),
            (r'凌晨.*?(\d{1,2})点半', 'early_morning_half'),
            (r'中午.*?(\d{1,2})点半', 'noon_half'),
            (r'上午.*?(\d{1,2})[:点]?(\d{1,2})?', 'morning'),
            (r'下午.*?(\d{1,2})[:点]?(\d{1,2})?', 'afternoon'),
            (r'晚上.*?(\d{1,2})[:点]?(\d{1,2})?', 'evening'),
            (r'凌晨.*?(\d{1,2})[:点]?(\d{1,2})?', 'early_morning'),
            (r'中午.*?(\d{1,2})[:点]?(\d{1,2})?', 'noon'),
            # 24小时制时间
            (r'(\d{1,2}):(\d{2})', 'exact'),
            # 数字+点的形式，需要根据上下文判断
            (r'(\d{1,2})点(?:(\d{1,2})分?)?', 'context_dependent')
        ]
        
        for pattern, time_type in time_patterns:
            matches = re.findall(pattern, content_lower)
            if matches:
                match = matches[0]
                
                if time_type == 'morning_half':
                    # 上午X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 上午12点半是凌晨0点半
                        hour = 0
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'morning':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:
                        hour = 0
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'afternoon_half':
                    # 下午X点半
                    hour = int(match)
                    minute = 30
                    if hour < 12:  # 下午1-11点半需要+12
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'afternoon':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour < 12:
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'evening_half':
                    # 晚上X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 晚上12点半是午夜0点半，不是中午12点半
                        hour = 0
                    elif hour < 12:  # 晚上1-11点半需要+12
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'evening':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:  # 晚上12点是午夜，不是中午
                        hour = 0
                    elif hour < 12:
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'early_morning_half':
                    # 凌晨X点半
                    hour = int(match)
                    minute = 30
                    if hour == 12:  # 凌晨12点半是午夜0点半
                        hour = 0
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'early_morning':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour == 12:
                        hour = 0
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'noon_half':
                    # 中午X点半
                    hour = int(match)
                    minute = 30
                    if hour != 12:  # 中午非12点半需要+12
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'noon':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    if hour != 12:
                        hour += 12
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'exact':
                    hour = int(match[0])
                    minute = int(match[1])
                    if hour > 23:
                        hour = 23
                    if minute > 59:
                        minute = 59
                    parsed_time = f"{hour:02d}:{minute:02d}"
                    
                elif time_type == 'context_dependent':
                    hour = int(match[0])
                    minute = int(match[1]) if match[1] else 0
                    
                    if hour >= 1 and hour <= 6:
                        if '凌晨' in content_lower or '早上' in content_lower:
                            pass
                        else:
                            hour += 12 if hour != 12 else 0
                    elif hour >= 7 and hour <= 11:
                        if '晚上' in content_lower or '下午' in content_lower:
                            hour += 12
                    elif hour == 12:
                        if '晚上' in content_lower:
                            hour = 0
                        elif '中午' in content_lower:
                            pass
                    elif hour >= 13 and hour <= 23:
                        pass
                        
                    parsed_time = f"{hour:02d}:{minute:02d}"
                
                break
        
        time_result = {
            'target_date': parsed_date,
            'start_time': parsed_time,
            'end_time': None,
            'is_all_day': parsed_time is None,
            'time_description': f'本地解析: 日期={parsed_date}, 时间={parsed_time or "全天"}',
            'confidence': 1.0
        }
        
        return jsonify({
            'input_content': content,
            'current_time_info': {
                'formatted_time': current_time_info['formatted_time'],
                'date_only': current_time_info['date_only'],
                'time_only': current_time_info['time_only'],
                'weekday_cn': current_time_info['weekday_cn']
            },
            'ai_time_result': time_result,
            'api_config': {
                'provider': 'local',
                'model': 'unified_time_logic',
                'has_api_key': True
            },
            'success': bool(time_result)
        })
            
    except Exception as e:
        return jsonify({
            'error': f'时间解析测试失败: {str(e)}',
            'success': False
        }), 500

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
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 优化的查询：只获取待办事项分类的数据
        # 日历只显示待办事项看板中的内容
        query = '''
            SELECT id, title, content, category, due_date, due_time, priority, 
                   is_completed, created_at, updated_at, sub_category, tags
            FROM content 
            WHERE user_id = ? 
            AND category = 'todo'
            AND (is_deleted IS NULL OR is_deleted = 0)
            AND (
                (due_date IS NOT NULL AND due_date BETWEEN ? AND ?) OR
                (due_date IS NULL AND DATE(created_at) BETWEEN ? AND ?)
            )
            ORDER BY 
                CASE WHEN due_date IS NOT NULL THEN due_date ELSE DATE(created_at) END,
                CASE WHEN due_time IS NOT NULL THEN due_time ELSE '00:00' END
        '''
        
        print(f"执行查询（仅待办事项），用户ID: {session['user_id']}, 日期范围: {start_date} 到 {end_date}")
        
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

@app.route('/api/calendar/add-event', methods=['POST'])
def add_calendar_event():
    """直接添加日历事件API（仅添加到日历，不创建待办事项）"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    content = data.get('content', '').strip()
    
    if not content:
        return jsonify({'error': '事件内容不能为空'}), 400
    
    try:
        # 直接使用本地分类（避免AI分类创建待办事项）
        classification = classify_content_local(content)
        
        # 强制分类为calendar，确保只创建日历事件
        classification['category'] = 'calendar'
        
        # 如果没有解析到日期，默认为今天
        if not classification.get('due_date'):
            classification['due_date'] = datetime.now().strftime('%Y-%m-%d')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 获取当前时间
        current_time = get_current_time_str()
        
        # 创建日历事件
        cursor.execute('''
            INSERT INTO content (
                user_id, title, content, content_type, category, tags,
                due_date, due_time, priority, is_encrypted, sub_category,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'],
            classification.get('title', content[:20]),
            content,
            'text',
            'calendar',  # 强制为calendar分类
            json.dumps(classification.get('tags', [])),
            classification.get('due_date'),
            classification.get('due_time'),
            classification.get('priority', 1),
            0,  # 日历事件不加密
            None,  # 日历事件不使用子分类
            current_time,
            current_time
        ))
        
        content_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # 返回详细信息给前端
        return jsonify({
            'success': True,
            'content_id': content_id,
            'event_data': {
                'title': classification.get('title', content[:20]),
                'content': content,
                'due_date': classification.get('due_date'),
                'due_time': classification.get('due_time'),
                'is_all_day': classification.get('due_time') is None,
                'priority': classification.get('priority', 1),
                'tags': classification.get('tags', [])
            },
            'time_info': {
                'parsed_date': classification.get('due_date'),
                'parsed_time': classification.get('due_time'),
                'description': f"日期: {classification.get('due_date')}, 时间: {classification.get('due_time') or '全天'}"
            }
        })
        
    except Exception as e:
        print(f"添加日历事件错误: {e}")
        return jsonify({'error': f'添加日历事件失败: {str(e)}'}), 500

@app.route('/api/debug/todo-calendar-sync', methods=['GET'])
def debug_todo_calendar_sync():
    """调试API：检查待办事项和日历同步状态"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    try:
        conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    content_ids = []  # 保存所有文件的content_id
    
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
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 使用Python time包获取当前时间
        current_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.execute('''
            INSERT INTO content (user_id, title, content, content_type, category, file_path, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], filename, f'上传的文件: {file.filename}', 
              'file', category, web_path, current_time, current_time))
        
        content_id = cursor.lastrowid
        content_ids.append(content_id)
        
        conn.commit()
        conn.close()
        
        uploaded_files.append({
            'filename': filename,
            'original_name': file.filename,
            'category': category,
            'content_id': content_id
        })
    
    # 为上传的文件生成分类信息，便于前端显示标签
    # 获取第一个文件的分类作为主要分类
    main_category = uploaded_files[0]['category'] if uploaded_files else 'files'
    
    return jsonify({
        'success': True,
        'files': uploaded_files,
        'count': len(uploaded_files),
        'classification': {
            'category': main_category,
            'title': f'上传 {len(uploaded_files)} 个文件',
            'tags': [],
            'priority': 1
        },
        'content_id': content_ids[0] if content_ids else None
    })

@app.route('/api/search')
def search_content():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    query = request.args.get('q', '').strip()
    category = request.args.get('category', '')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 构建增强的搜索SQL - 支持多字段搜索
    if query:
        # 如果有查询关键词，在多个字段中搜索
        sql = '''
            SELECT * FROM content 
            WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0) 
            AND (
                title LIKE ? OR 
                content LIKE ? OR 
                tags LIKE ? OR 
                sub_category LIKE ? OR
                file_path LIKE ?
            )
        '''
        params = [
            session['user_id'], 
            f'%{query}%',  # title
            f'%{query}%',  # content
            f'%{query}%',  # tags
            f'%{query}%',  # sub_category
            f'%{query}%'   # file_path
        ]
    else:
        # 如果没有查询关键词，只按分类过滤
        sql = '''
            SELECT * FROM content 
            WHERE user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        '''
        params = [session['user_id']]
    
    # 添加分类过滤
    if category:
        sql += ' AND category = ?'
        params.append(category)
    
    # 智能排序：优先级 + 相关性 + 时间
    if query:
        sql += '''
            ORDER BY 
                CASE 
                    WHEN title LIKE ? THEN 1
                    WHEN content LIKE ? THEN 2
                    WHEN tags LIKE ? THEN 3
                    WHEN sub_category LIKE ? THEN 4
                    ELSE 5
                END,
                priority DESC,
                created_at DESC 
            LIMIT 100
        '''
        # 添加排序用的参数
        params.extend([f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%'])
    else:
        sql += ' ORDER BY created_at DESC LIMIT 100'
    
    print(f"搜索查询: 关键词='{query}', 分类='{category}', 用户ID={session['user_id']}")
    
    cursor.execute(sql, params)
    content = cursor.fetchall()
    conn.close()
    
    # 转换为字典格式并增强数据  
    content_list = []
    for item in content:
        try:
            # 安全获取tags
            tags = []
            if item[6]:
                try:
                    tags = json.loads(item[6]) if item[6] != '[]' else []
                    if not isinstance(tags, list):
                        tags = []
                except json.JSONDecodeError:
                    tags = []
            
            # 计算搜索匹配度分数（用于前端排序优化）
            match_score = 0
            if query:
                query_lower = query.lower()
                title = (item[2] or '').lower()
                content = (item[3] or '').lower()
                tags_str = ' '.join(tags).lower()
                sub_cat = (item[11] or '').lower()
                
                if query_lower in title:
                    match_score += 10
                if query_lower in content:
                    match_score += 5
                if query_lower in tags_str:
                    match_score += 3
                if query_lower in sub_cat:
                    match_score += 2
            
            content_list.append({
                'id': item[0],
                'title': item[2] if item[2] else (item[3][:20] if item[3] else '无标题'),
                'content': item[3] or '',
                'content_type': item[4] or 'text',
                'category': item[5] or 'default',
                'tags': tags,
                'sub_category': item[11] or '',  # sub_category在索引11
                'priority': item[14] if item[14] is not None else 1,  # priority在索引14
                'due_date': item[12],  # due_date在索引12
                'due_time': item[13],  # due_time在索引13
                'is_completed': bool(item[15]) if item[15] is not None else False,  # is_completed在索引15
                'file_path': item[7] or '',  # file_path在索引7
                'created_at': item[10],  # created_at在索引10
                'match_score': match_score  # 搜索匹配度分数
            })
        except (IndexError, TypeError) as e:
            print(f"处理搜索结果时出错: {e}, item: {item}")
            continue
    
    print(f"搜索完成: 找到 {len(content_list)} 条结果")
    return jsonify(content_list)

@app.route('/api/content/delete', methods=['POST'])
def soft_delete_content():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json() or {}
    content_id = data.get('id')
    if not content_id:
        return jsonify({'error': '缺少内容ID'}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    # 读取原始内容
    cursor.execute('SELECT * FROM content WHERE id = ? AND user_id = ?', (content_id, session['user_id']))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({'error': '内容不存在'}), 404
    
    # 获取内容信息（字段索引基于数据库结构）
    original_content = row[3]  # content字段
    original_category = row[5]  # category字段
    original_due_date = row[12] if len(row) > 12 else None  # due_date字段
    original_due_time = row[13] if len(row) > 13 else None  # due_time字段
    
    # 标记删除 - 使用统一的时间函数
    current_time = get_current_time_str()
    cursor.execute('''
        UPDATE content SET is_deleted = 1, deleted_at = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
    ''', (current_time, current_time, content_id, session['user_id']))
    
    # 如果删除的是待办事项，同时查找并删除对应的日历事件
    if original_category == 'todo' and original_content:
        try:
            print(f"🔍 查找对应的日历事件进行同步删除: 内容='{original_content}', 日期={original_due_date}")
            
            # 🆕 优化匹配逻辑：使用更灵活的匹配条件
            deleted_calendar_count = 0
            
            # 策略1：精确匹配（内容+日期）
            if original_due_date:
                cursor.execute('''
                    SELECT id, content FROM content 
                    WHERE user_id = ? AND category = ? AND content = ? AND due_date = ?
                    AND (is_deleted IS NULL OR is_deleted = 0)
                ''', (session['user_id'], 'calendar', original_content, original_due_date))
                exact_matches = cursor.fetchall()
                
                for calendar_row in exact_matches:
                    calendar_id = calendar_row[0]
                    cursor.execute('''
                        UPDATE content SET is_deleted = 1, deleted_at = ?, updated_at = ?
                        WHERE id = ? AND user_id = ?
                    ''', (current_time, current_time, calendar_id, session['user_id']))
                    deleted_calendar_count += 1
                    print(f"✅ 精确匹配删除日历事件: {calendar_id}")
            
            # 策略2：如果精确匹配没找到，尝试内容匹配（只针对相同日期或无日期的事项）
            if deleted_calendar_count == 0:
                if original_due_date:
                    # 有日期的情况：匹配内容和日期
                    cursor.execute('''
                        SELECT id, content FROM content 
                        WHERE user_id = ? AND category = ? AND due_date = ?
                        AND (is_deleted IS NULL OR is_deleted = 0)
                        AND (content = ? OR content LIKE ?)
                    ''', (session['user_id'], 'calendar', original_due_date, original_content, f'%{original_content.strip()}%'))
                else:
                    # 无日期的情况：只匹配内容
                    cursor.execute('''
                        SELECT id, content FROM content 
                        WHERE user_id = ? AND category = ? AND due_date IS NULL
                        AND (is_deleted IS NULL OR is_deleted = 0)
                        AND (content = ? OR content LIKE ?)
                    ''', (session['user_id'], 'calendar', original_content, f'%{original_content.strip()}%'))
                
                fuzzy_matches = cursor.fetchall()
                
                for calendar_row in fuzzy_matches:
                    calendar_id = calendar_row[0]
                    calendar_content = calendar_row[1]
                    # 额外验证：确保内容相似度较高
                    if (original_content.strip() in calendar_content or 
                        calendar_content.strip() in original_content or
                        original_content.strip() == calendar_content.strip()):
                        cursor.execute('''
                            UPDATE content SET is_deleted = 1, deleted_at = ?, updated_at = ?
                            WHERE id = ? AND user_id = ?
                        ''', (current_time, current_time, calendar_id, session['user_id']))
                        deleted_calendar_count += 1
                        print(f"✅ 模糊匹配删除日历事件: {calendar_id} ('{calendar_content}')")
            
            if deleted_calendar_count > 0:
                print(f"🎯 成功同步删除了 {deleted_calendar_count} 个日历事件")
            else:
                print(f"⚠️ 未找到匹配的日历事件进行同步删除")
                
        except Exception as e:
            print(f"❌ 同步删除日历事件时出错: {e}")
            # 即使日历同步删除失败，也不影响主要的删除操作
    # 备份快照
    try:
        colnames = [d[1] for d in get_db_connection().execute('PRAGMA table_info(content)')]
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
    conn = get_db_connection()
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
    conn = get_db_connection()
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
    conn = get_db_connection()
    cursor = conn.cursor()
    # 使用统一的时间函数
    current_time = get_current_time_str()
    
    # 获取所有已删除的待办事项，以便同步恢复对应的日历事件
    try:
        cursor.execute('''
            SELECT id, content, due_date FROM content 
            WHERE user_id = ? AND category = 'todo' AND is_deleted = 1
        ''', (session['user_id'],))
        deleted_todos = cursor.fetchall()
        
        # 为每个待办事项查找并恢复对应的日历事件
        for todo_id, todo_content, todo_due_date in deleted_todos:
            search_conditions = ['user_id = ?', 'category = ?', 'content = ?', 'is_deleted = 1']
            search_params = [session['user_id'], 'calendar', todo_content]
            
            if todo_due_date:
                search_conditions.append('due_date = ?')
                search_params.append(todo_due_date)
            
            search_sql = f"SELECT id FROM content WHERE {' AND '.join(search_conditions)}"
            cursor.execute(search_sql, search_params)
            calendar_events = cursor.fetchall()
            
            # 同步恢复对应的日历事件
            for calendar_row in calendar_events:
                calendar_id = calendar_row[0]
                print(f"批量恢复时同步恢复日历事件: {calendar_id}")
    except Exception as e:
        print(f"批量恢复时同步恢复日历事件出错: {e}")
    
    # 恢复所有已删除的内容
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
    conn = get_db_connection()
    cursor = conn.cursor()
    # 使用统一的时间函数
    current_time = get_current_time_str()
    
    # 在恢复之前，获取要恢复的内容信息，以便同步恢复对应的日历事件
    for content_id in content_ids:
        try:
            # 获取内容信息
            cursor.execute('SELECT content, category, due_date FROM content WHERE id = ? AND user_id = ?', 
                         (content_id, session['user_id']))
            row = cursor.fetchone()
            
            if row and row[1] == 'todo':  # 如果是待办事项
                original_content = row[0]
                original_due_date = row[2] if len(row) > 2 else None
                
                # 查找对应的已删除日历事件
                search_conditions = ['user_id = ?', 'category = ?', 'content = ?', 'is_deleted = 1']
                search_params = [session['user_id'], 'calendar', original_content]
                
                if original_due_date:
                    search_conditions.append('due_date = ?')
                    search_params.append(original_due_date)
                
                search_sql = f"SELECT id FROM content WHERE {' AND '.join(search_conditions)}"
                cursor.execute(search_sql, search_params)
                calendar_events = cursor.fetchall()
                
                # 同步恢复对应的日历事件
                for calendar_row in calendar_events:
                    calendar_id = calendar_row[0]
                    cursor.execute('''
                        UPDATE content SET is_deleted = 0, deleted_at = NULL, updated_at = ?
                        WHERE id = ? AND user_id = ?
                    ''', (current_time, calendar_id, session['user_id']))
                    print(f"同步恢复日历事件: {calendar_id}")
        except Exception as e:
            print(f"同步恢复日历事件时出错: {e}")
            # 即使日历同步恢复失败，也不影响主要的恢复操作
    
    # 恢复选中的内容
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
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 首先获取当前记录的信息
        cursor.execute('''
            SELECT content, due_date, due_time, category
            FROM content 
            WHERE id = ? AND user_id = ?
        ''', (content_id, session['user_id']))
        
        record = cursor.fetchone()
        if not record:
            conn.close()
            return jsonify({'error': '记录不存在'}), 404
        
        content_text, due_date, due_time, category = record
        
        # 使用统一的时间函数
        current_time = get_current_time_str()
        
        # 🔥 关键修复：同步更新所有相同内容的记录（待办事项和日历事项）
        # 更新当前记录
        cursor.execute('''
            UPDATE content 
            SET is_completed = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
        ''', (is_completed, current_time, content_id, session['user_id']))
        
        updated_count = cursor.rowcount
        
        # 🆕 同步更新相关记录（相同内容、相同日期时间的其他分类记录）
        if due_date and due_time:
            # 如果有日期和时间，更新所有相同内容、日期、时间的记录
            cursor.execute('''
                UPDATE content 
                SET is_completed = ?, updated_at = ?
                WHERE user_id = ? AND content = ? AND due_date = ? AND due_time = ? 
                AND id != ? AND (is_deleted IS NULL OR is_deleted = 0)
            ''', (is_completed, current_time, session['user_id'], content_text, due_date, due_time, content_id))
            sync_count = cursor.rowcount
        elif due_date:
            # 如果只有日期，更新所有相同内容、日期的记录
            cursor.execute('''
                UPDATE content 
                SET is_completed = ?, updated_at = ?
                WHERE user_id = ? AND content = ? AND due_date = ? 
                AND id != ? AND (is_deleted IS NULL OR is_deleted = 0)
            ''', (is_completed, current_time, session['user_id'], content_text, due_date, content_id))
            sync_count = cursor.rowcount
        else:
            # 如果没有日期，更新所有相同内容的记录（谨慎处理）
            cursor.execute('''
                UPDATE content 
                SET is_completed = ?, updated_at = ?
                WHERE user_id = ? AND content = ? 
                AND id != ? AND (is_deleted IS NULL OR is_deleted = 0)
                AND due_date IS NULL AND due_time IS NULL
            ''', (is_completed, current_time, session['user_id'], content_text, content_id))
            sync_count = cursor.rowcount
        
        if updated_count > 0:
            conn.commit()
            print(f"✅ 完成状态同步: 主记录更新={updated_count}, 同步记录更新={sync_count}")
            conn.close()
            return jsonify({
                'success': True, 
                'updated_count': updated_count,
                'synced_count': sync_count,
                'message': f'已更新 {updated_count + sync_count} 条相关记录'
            })
        else:
            conn.close()
            return jsonify({'error': '操作失败'}), 400
            
    except Exception as e:
        print(f"❌ 切换完成状态出错: {e}")
        conn.close()
        return jsonify({'error': f'操作失败: {str(e)}'}), 500

@app.route('/api/content/<int:content_id>', methods=['GET'])
def get_content_by_id(content_id):
    """获取单个内容项的详细信息"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    conn = get_db_connection()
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
    
    # 首先检查该分类是否有内容（包括已删除的）
    cursor.execute('''
        SELECT COUNT(*) as total_count,
               COUNT(CASE WHEN is_deleted = 0 THEN 1 END) as active_count
        FROM content
        WHERE user_id = ? AND category = ?
    ''', (user_id, category))
    
    count_result = cursor.fetchone()
    total_count, active_count = count_result if count_result else (0, 0)
    
    print(f"[分享访问] 分享ID: {share_id}, 分类: {category}, 总内容数: {total_count}, 未删除内容数: {active_count}")
    
    # 如果有内容但都被删除了，返回特定错误
    if total_count > 0 and active_count == 0:
        conn.close()
        return render_template('error.html', 
                             error_message='分享的内容已被删除，无法访问。请联系分享者确认。'), 404
    
    # 如果分类本身就没有内容，返回另一种错误
    if total_count == 0:
        conn.close()
        return render_template('error.html', 
                             error_message=f'分享的{category}看板中没有任何内容。'), 404
    
    # 获取分类内容（未删除的）
    cursor.execute('''
        SELECT id, title, content, content_type, tags, priority, due_date, due_time, 
               is_completed, file_path, created_at, updated_at, sub_category
        FROM content
        WHERE user_id = ? AND category = ? AND (is_deleted IS NULL OR is_deleted = 0)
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
        # 修复：使用正确的项目根目录路径
        if file_path.startswith('static/uploads/'):
            # 对于上传的文件，使用项目根目录
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            full_path = os.path.join(project_root, file_path)
        else:
            # 对于其他文件，使用app.root_path
            actual_path = file_path.lstrip('/')
            full_path = os.path.join(app.root_path, actual_path)
        
        print(f"🔍 下载文件路径调试:")
        print(f"   - 原始file_path: {file_path}")
        print(f"   - 构建的full_path: {full_path}")
        print(f"   - 文件是否存在: {os.path.exists(full_path)}")
        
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

# 静态文件路由 - 用于提供上传的文件
@app.route('/static/uploads/<filename>')
def uploaded_file(filename):
    """提供上传的文件"""
    try:
        # 使用绝对路径确保正确找到文件
        upload_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'uploads')
        upload_folder = os.path.abspath(upload_folder)
        print(f"尝试访问文件: {filename}, 上传文件夹: {upload_folder}")
        
        if not os.path.exists(upload_folder):
            print(f"上传文件夹不存在: {upload_folder}")
            return jsonify({'error': '上传文件夹不存在'}), 404
            
        file_path = os.path.join(upload_folder, filename)
        if not os.path.exists(file_path):
            print(f"文件不存在: {file_path}")
            return jsonify({'error': '文件不存在'}), 404
            
        return send_from_directory(upload_folder, filename)
    except Exception as e:
        print(f"静态文件访问错误: {e}")
        return jsonify({'error': '文件不存在'}), 404

# 分享文件下载路由
@app.route('/download-shared/<share_id>/<int:content_id>')
def download_shared_file(share_id, content_id):
    """通过分享链接下载文件"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 验证分享链接有效性
        cursor.execute('''
            SELECT user_id, expires_at, is_active
            FROM board_shares
            WHERE share_id = ? AND category = 'files'
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        if not share_info:
            return jsonify({'error': '分享链接无效'}), 404
        
        user_id, expires_at, is_active = share_info
        
        # 检查分享是否有效
        if not is_active:
            return jsonify({'error': '分享链接已被禁用'}), 403
        
        # 检查是否过期
        if expires_at:
            expire_time = datetime.fromisoformat(expires_at)
            current_time = datetime.fromtimestamp(time.time())
            if current_time > expire_time:
                return jsonify({'error': '分享链接已过期'}), 403
        
        # 验证文件是否在分享列表中
        cursor.execute('''
            SELECT content
            FROM share_comments
            WHERE share_id = ? AND content_id = 0 AND commenter_name = 'system'
        ''', (share_id,))
        
        file_ids_data = cursor.fetchone()
        if not file_ids_data:
            return jsonify({'error': '分享数据不存在'}), 404
        
        try:
            file_ids = json.loads(file_ids_data[0])
        except json.JSONDecodeError:
            return jsonify({'error': '分享数据格式错误'}), 404
        
        if content_id not in file_ids:
            return jsonify({'error': '文件不在分享列表中'}), 403
        
        # 获取文件信息
        cursor.execute('''
            SELECT file_path, title, content
            FROM content
            WHERE id = ? AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', (content_id, user_id))
        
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
        
        # 获取原始文件名
        original_filename = title
        if not original_filename or original_filename == '无标题':
            original_filename = os.path.basename(file_path)
        
        from flask import send_file
        return send_file(full_path, as_attachment=True, download_name=original_filename)
        
    except Exception as e:
        print(f"分享文件下载错误: {e}")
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
    
    conn = get_db_connection()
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
        
        # 生成唯一分享ID，确保不重复
        import uuid
        while True:
            share_id = str(uuid.uuid4())[:8]
            # 检查是否已存在
            cursor.execute('SELECT COUNT(*) FROM board_shares WHERE share_id = ?', (share_id,))
            if cursor.fetchone()[0] == 0:
                break
        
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
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        print(f"[分享访问] 开始访问分享ID: {share_id}")
        
        # 获取分享信息
        cursor.execute('''
            SELECT user_id, expires_at, is_active
            FROM board_shares
            WHERE share_id = ? AND category = 'files'
        ''', (share_id,))
        
        share_info = cursor.fetchone()
        print(f"[分享访问] 查询分享信息结果: {share_info}")
        
        if not share_info:
            print(f"[分享访问] 错误: 分享链接不存在 - 分享ID: {share_id}")
            
            # 检查是否存在该分享ID但category不是files
            cursor.execute('SELECT category FROM board_shares WHERE share_id = ?', (share_id,))
            other_category = cursor.fetchone()
            if other_category:
                print(f"[分享访问] 该分享ID存在但category是: {other_category[0]}")
                return render_template('error.html', 
                                     error_message=f'此链接用于分享{other_category[0]}内容，请使用正确的访问链接'), 400
            
            return render_template('error.html', 
                                 error_message='分享链接不存在，请检查链接是否正确'), 404
        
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
        print(f"[分享访问] 文件IDs查询结果: {file_ids_data}")
        
        if not file_ids_data:
            print(f"[分享访问] 错误: 分享数据损坏 - 没有找到文件IDs，分享ID: {share_id}")
            return render_template('error.html', 
                                 error_message='分享数据损坏，无法找到文件信息。可能是分享创建时出现了问题。'), 404
        
        try:
            file_ids = json.loads(file_ids_data[0])
            print(f"[分享访问] 解析的文件IDs: {file_ids}")
        except json.JSONDecodeError as e:
            print(f"[分享访问] 错误: JSON解析失败 - {e}")
            return render_template('error.html', error_message='分享数据格式错误'), 404
        
        # 获取文件详情
        placeholders = ','.join(['?'] * len(file_ids))
        cursor.execute(f'''
            SELECT id, title, content, file_path, created_at
            FROM content
            WHERE id IN ({placeholders}) AND user_id = ? AND (is_deleted IS NULL OR is_deleted = 0)
        ''', file_ids + [user_id])
        
        files = cursor.fetchall()
        print(f"[分享访问] 查询到 {len(files)} 个文件，期望 {len(file_ids)} 个")
        
        # 检查是否有文件被删除或不存在
        if len(files) != len(file_ids):
            missing_ids = set(file_ids) - set(file[0] for file in files)
            print(f"[分享访问] 警告: 部分文件不存在，缺失的文件IDs: {missing_ids}")
        
        if len(files) == 0:
            print(f"[分享访问] 错误: 所有分享的文件都不存在或已被删除")
            return render_template('error.html', 
                                 error_message='分享的所有文件都已被删除或不存在，无法访问。请联系分享者确认。'), 404
        
        # 如果只有部分文件可用，在日志中记录但继续显示可用的文件
        if len(files) < len(file_ids):
            print(f"[分享访问] 部分文件已被删除，显示剩余的 {len(files)} 个文件")
        
        # 获取分享者信息
        cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
        owner = cursor.fetchone()
        owner_name = owner[0] if owner else '未知用户'
        print(f"[分享访问] 分享者: {owner_name} (ID: {user_id})")
        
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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
    
    conn = get_db_connection()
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

@app.route('/api/content/custom', methods=['GET'])
def get_custom_kanban_content():
    """获取自定义看板的内容"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    sub_category = request.args.get('sub_category', '')
    if not sub_category:
        return jsonify({'error': '自定义看板名称不能为空'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 查询属于指定自定义看板的内容
        # 修复：显示所有sub_category匹配的内容，不管category是什么
        cursor.execute('''
            SELECT 
                id, title, content, category, sub_category, tags, 
                file_path, content_type, created_at, updated_at,
                priority, is_completed, due_date, due_time
            FROM content
            WHERE user_id = ? 
                AND sub_category = ?
                AND (is_deleted IS NULL OR is_deleted = 0)
            ORDER BY created_at DESC
        ''', (session['user_id'], sub_category))
        
        content_items = cursor.fetchall()
        
        # 转换为字典格式
        items = []
        for item in content_items:
            item_dict = {
                'id': item[0],
                'title': item[1] or '无标题',
                'content': item[2] or '',
                'category': item[3],
                'sub_category': item[4],
                'tags': json.loads(item[5]) if item[5] else [],
                'file_path': item[6],
                'content_type': item[7],
                'created_at': item[8],
                'updated_at': item[9],
                'priority': item[10],
                'is_completed': item[11],
                'due_date': item[12],
                'due_time': item[13]
            }
            items.append(item_dict)
        
        print(f"为用户 {session['user_id']} 加载自定义看板 '{sub_category}' 的内容，共 {len(items)} 条记录")
        
        return jsonify({
            'success': True,
            'data': items,
            'total': len(items)
        })
        
    except Exception as e:
        print(f"获取自定义看板内容失败: {e}")
        return jsonify({'error': '获取内容失败'}), 500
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
        
        conn = get_db_connection()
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

@app.route('/api/chat/delete', methods=['POST'])
def delete_conversation():
    """删除单条聊天记录"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    if not data:
        return jsonify({'error': '请求数据为空'}), 400
    
    conversation_id = data.get('conversation_id')
    if not conversation_id:
        return jsonify({'error': '缺少对话ID'}), 400
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 首先验证这条对话是否属于当前用户
        cursor.execute('''
            SELECT id, message, response FROM conversations 
            WHERE id = ? AND user_id = ?
        ''', (conversation_id, session['user_id']))
        
        conversation = cursor.fetchone()
        if not conversation:
            conn.close()
            return jsonify({'error': '对话记录不存在或无权限删除'}), 404
        
        # 删除对话记录
        cursor.execute('''
            DELETE FROM conversations 
            WHERE id = ? AND user_id = ?
        ''', (conversation_id, session['user_id']))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': '聊天记录已删除',
            'deleted_id': conversation_id
        })
        
    except sqlite3.Error as e:
        return jsonify({'error': f'数据库操作失败: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'删除失败: {str(e)}'}), 500

@app.route('/api/calendar/clear-cache', methods=['POST'])
def clear_calendar_cache():
    """清理日历缓存API"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    try:
        # 这里主要是触发前端清理缓存的信号
        return jsonify({
            'success': True,
            'message': '日历缓存清理信号已发送',
            'timestamp': get_current_time_str()
        })
    except Exception as e:
        return jsonify({'error': f'清理缓存失败: {str(e)}'}), 500

@app.route('/api/chat/clear-all', methods=['POST'])
def clear_all_conversations():
    """清空所有聊天记录"""
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 检查当前用户的聊天记录数量
        cursor.execute('SELECT COUNT(*) FROM conversations WHERE user_id = ?', (session['user_id'],))
        count_before = cursor.fetchone()[0]
        
        # 删除当前用户的所有聊天记录
        cursor.execute('DELETE FROM conversations WHERE user_id = ?', (session['user_id'],))
        deleted_count = cursor.rowcount
        
        # 验证删除结果
        cursor.execute('SELECT COUNT(*) FROM conversations WHERE user_id = ?', (session['user_id'],))
        count_after = cursor.fetchone()[0]
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': f'成功清空了 {deleted_count} 条聊天记录',
            'deleted_count': deleted_count,
            'count_before': count_before,
            'count_after': count_after
        })
        
    except sqlite3.Error as e:
        return jsonify({'error': f'数据库操作失败: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'error': f'清空聊天记录失败: {str(e)}'}), 500

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=8888)
