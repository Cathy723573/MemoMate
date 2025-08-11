import os
import json
import sqlite3
import requests
from datetime import datetime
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
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 配置表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS config (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            api_provider TEXT DEFAULT 'dashscope',
            api_key TEXT,
            text_model TEXT DEFAULT 'qwen-plus',
            image_model TEXT DEFAULT 'wan2.2-t2i-flash',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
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
        return {
            'api_provider': config[2],
            'api_key': config[3],
            'text_model': config[4],
            'image_model': config[5]
        }
    return {
        'api_provider': 'dashscope',
        'api_key': '',
        'text_model': 'qwen-plus',
        'image_model': 'wan2.2-t2i-flash'
    }

# AI内容分类
def classify_content(content, config):
    if not config['api_key']:
        return classify_content_local(content)
    
    try:
        if config['api_provider'] == 'dashscope':
            headers = {
                'Authorization': f'Bearer {config["api_key"]}',
                'Content-Type': 'application/json'
            }
            
            system_prompt = """你是一个智能信息分类助手。请根据用户输入的内容，将其准确分类到以下看板之一，并提取相关标签。

看板分类规则：
1. calendar(日历) - 包含时间、日期、事件、会议、安排、提醒等
   关键词：今天、明天、下周、月底、会议、活动、安排、提醒、日程、时间、点、分、小时、上午、下午、晚上
   
2. todo(待办) - 需要完成的任务、工作项、行动项
   关键词：需要、要做、完成、任务、工作、办理、处理、解决、准备、联系、购买、学习
   
3. inspiration(备忘录) - 想法、创意、笔记、备忘、随想
   关键词：想法、创意、点子、灵感、想到、记住、备忘、笔记、随想、感悟、思考
   
4. links(链接) - 网址、链接、在线资源
   关键词：http、www、.com、.cn、链接、网址、网站、在线、访问
   
5. images(相册) - 图片、照片、截图、视觉内容
   关键词：图片、照片、截图、拍照、相片、图像、画面、视频
   
6. files(文件) - 文档、文件、资料
   关键词：文件、文档、PDF、Word、Excel、PPT、资料、报告、材料
   
7. password(保密) - 密码、账号、安全信息
   关键词：密码、账号、用户名、登录、账户、密钥、安全、凭证
   
8. default(默认) - 其他不明确分类的内容

请严格按照以下JSON格式返回结果：
{
  "category": "分类名",
  "title": "内容标题（从内容中提取或生成，不超过20字）",
  "tags": ["标签1", "标签2"],
  "priority": 1,
  "due_date": "YYYY-MM-DD",
  "due_time": "HH:MM"
}

注意：
- category必须是上述8种之一
- title要简洁明了，体现内容主题
- tags最多3个，提取关键信息
- priority: 1(低) 2(中) 3(高)，根据紧急程度判断
- due_date和due_time只在有明确时间信息时填写，格式严格按照示例
- 如果没有时间信息，due_date和due_time设为null"""
            
            data = {
                'model': config['text_model'],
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
                
                # 尝试解析JSON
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
                        result_data['title'] = content[:20]
                    if 'tags' not in result_data:
                        result_data['tags'] = []
                    if 'priority' not in result_data:
                        result_data['priority'] = 1
                    
                    return result_data
                    
                except json.JSONDecodeError:
                    print(f"JSON解析失败: {content_text}")
                    return classify_content_local(content)
        
        elif config['api_provider'] == 'openrouter':
            # OpenRouter API调用逻辑
            headers = {
                'Authorization': f'Bearer {config["api_key"]}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'model': config['text_model'],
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
                
                try:
                    if '```json' in content_text:
                        json_start = content_text.find('```json') + 7
                        json_end = content_text.find('```', json_start)
                        content_text = content_text[json_start:json_end].strip()
                    elif '{' in content_text and '}' in content_text:
                        json_start = content_text.find('{')
                        json_end = content_text.rfind('}') + 1
                        content_text = content_text[json_start:json_end]
                    
                    result_data = json.loads(content_text)
                    
                    if 'category' not in result_data:
                        result_data['category'] = 'default'
                    if 'title' not in result_data:
                        result_data['title'] = content[:20]
                    if 'tags' not in result_data:
                        result_data['tags'] = []
                    if 'priority' not in result_data:
                        result_data['priority'] = 1
                    
                    return result_data
                    
                except json.JSONDecodeError:
                    return classify_content_local(content)
                    
    except Exception as e:
        print(f"AI分类失败: {e}")
        return classify_content_local(content)
    
    return classify_content_local(content)

# 本地备用分类逻辑
def classify_content_local(content):
    content_lower = content.lower()
    
    # 关键词匹配规则
    calendar_keywords = ['今天', '明天', '下周', '下月', '会议', '活动', '安排', '提醒', '日程', '时间', '点', '分', '小时', '上午', '下午', '晚上', '月底', '周末']
    todo_keywords = ['需要', '要做', '完成', '任务', '工作', '办理', '处理', '解决', '准备', '联系', '购买', '学习', '做']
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
        'calendar': calculate_score(calendar_keywords),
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
    if best_category in ['calendar', 'todo']:
        if any(keyword in content_lower for keyword in ['重要', '紧急', '急']):
            tags.append('紧急')
        if any(keyword in content_lower for keyword in ['工作', '项目']):
            tags.append('工作')
    
    return {
        'category': best_category,
        'title': content[:20],
        'tags': tags,
        'priority': 2 if '紧急' in content_lower or '急' in content_lower else 1,
        'due_date': None,
        'due_time': None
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
            return redirect(url_for('index'))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template('register.html', error='用户名已存在')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/config', methods=['GET', 'POST'])
def config():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        data = request.get_json()
        
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE config SET 
            api_provider = ?, api_key = ?, text_model = ?, image_model = ?
            WHERE user_id = ?
        ''', (data['api_provider'], data['api_key'], data['text_model'], 
              data['image_model'], session['user_id']))
        
        if cursor.rowcount == 0:
            cursor.execute('''
                INSERT INTO config (user_id, api_provider, api_key, text_model, image_model)
                VALUES (?, ?, ?, ?, ?)
            ''', (session['user_id'], data['api_provider'], data['api_key'], 
                  data['text_model'], data['image_model']))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
    
    config_data = get_user_config(session['user_id'])
    return render_template('config.html', config=config_data)

@app.route('/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    data = request.get_json()
    message = data.get('message', '')
    
    # 获取用户配置
    config = get_user_config(session['user_id'])
    
    # AI分类
    classification = classify_content(message, config)
    
    # 保存内容
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    # 构建插入SQL
    cursor.execute('''
        INSERT INTO content (
            user_id, title, content, content_type, category, tags, 
            due_date, due_time, priority
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        session['user_id'], 
        classification.get('title', message[:20]),
        message, 
        'text',
        classification['category'], 
        json.dumps(classification.get('tags', [])),
        classification.get('due_date'),
        classification.get('due_time'),
        classification.get('priority', 1)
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
        'default': '默认看板'
    }
    
    category_name = category_names.get(classification['category'], '默认看板')
    response_parts = [f"✅ 已将内容保存到【{category_name}】"]
    
    if classification.get('title'):
        response_parts.append(f"📝 标题：{classification['title']}")
    
    if classification.get('tags'):
        response_parts.append(f"🏷️ 标签：{', '.join(classification['tags'])}")
    
    if classification.get('priority', 1) > 1:
        priority_text = {2: '中优先级', 3: '高优先级'}
        response_parts.append(f"⚡ {priority_text.get(classification['priority'], '')}")
    
    if classification.get('due_date'):
        due_text = classification['due_date']
        if classification.get('due_time'):
            due_text += f" {classification['due_time']}"
        response_parts.append(f"📅 截止时间：{due_text}")
    
    response_text = '\n'.join(response_parts)
    
    # 保存对话历史
    cursor.execute('''
        INSERT INTO conversations (user_id, message, response)
        VALUES (?, ?, ?)
    ''', (session['user_id'], message, response_text))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'response': response_text,
        'classification': classification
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
        WHERE user_id = ? 
        GROUP BY category
    ''', (session['user_id'],))
    
    stats = dict(cursor.fetchall())
    
    cursor.execute('''
        SELECT * FROM content 
        WHERE user_id = ? 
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
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM content 
        WHERE user_id = ? AND category = ?
        ORDER BY created_at DESC
    ''', (session['user_id'], category))
    
    content = cursor.fetchall()
    conn.close()
    
    # 转换为字典格式
    content_list = []
    for item in content:
        content_list.append({
            'id': item[0],
            'title': item[2] if item[2] else item[3][:20],  # title或content前20字符
            'content': item[3],
            'content_type': item[4],
            'category': item[5],
            'tags': json.loads(item[6]) if item[6] else [],
            'priority': item[14] if len(item) > 14 else 1,  # 修正索引
            'due_date': item[12] if len(item) > 12 else None,  # 修正索引
            'due_time': item[13] if len(item) > 13 else None,  # 修正索引
            'is_completed': bool(item[15]) if len(item) > 15 else False,  # 修正索引
            'created_at': item[10] if len(item) > 10 else None  # 修正索引
        })
    
    return jsonify(content_list)

@app.route('/api/stats')
def get_stats():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    
    conn = sqlite3.connect('memomate.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT category, COUNT(*) as count 
        FROM content 
        WHERE user_id = ? 
        GROUP BY category
    ''', (session['user_id'],))
    
    stats = dict(cursor.fetchall())
    
    # 计算总数
    cursor.execute('SELECT COUNT(*) FROM content WHERE user_id = ?', (session['user_id'],))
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
        # 添加时间戳防止文件名冲突
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        file.save(file_path)
        
        # 根据文件类型自动分类
        file_ext = filename.lower().split('.')[-1]
        if file_ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
            category = 'images'
        elif file_ext in ['pdf', 'doc', 'docx', 'txt', 'rtf']:
            category = 'files'
        else:
            category = 'files'
        
        # 保存文件信息到数据库
        conn = sqlite3.connect('memomate.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO content (user_id, title, content, content_type, category, file_path)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session['user_id'], filename, f'上传的文件: {file.filename}', 
              'file', category, file_path))
        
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
        WHERE user_id = ? AND (title LIKE ? OR content LIKE ?)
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
        content_list.append({
            'id': item[0],
            'title': item[2],
            'content': item[3],
            'content_type': item[4],
            'category': item[5],
            'tags': json.loads(item[6]) if item[6] else [],
            'created_at': item[9]
        })
    
    return jsonify(content_list)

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
    
    cursor.execute('''
        UPDATE content 
        SET is_completed = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
    ''', (is_completed, content_id, session['user_id']))
    
    if cursor.rowcount > 0:
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    else:
        conn.close()
        return jsonify({'error': '操作失败'}), 400

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=8888)
