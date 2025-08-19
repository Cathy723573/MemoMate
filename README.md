# 记己人 MemoMate - 智能信息管理助手

一个基于AI的智能信息管理系统，帮助用户高效收集、分类、管理和分享碎片化信息。

## ✨ 主要特性

- 🤖 **AI智能分类**: 自动识别和分类用户输入的内容
- 📊 **多维看板**: 8种专业看板管理不同类型信息
- 💬 **自然语言交互**: 通过对话方式管理信息
- 🎨 **现代化UI**: 仿WPS AI风格，紫色渐变设计
- 🔒 **数据安全**: 加密存储敏感信息
- 📱 **响应式设计**: 完美适配各种设备
- 🚀 **高性能**: 基于Flask + SQLite，轻量高效

## 🚀 快速开始

### 环境要求

- Python 3.8+
- pip

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd AIhacker
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **启动应用**
```bash
python app.py
```

4. **访问应用**
打开浏览器访问: http://localhost:8888

### 初次使用

1. 点击"立即注册"创建账号
2. 登录后进入"设置"页面配置API密钥
3. 开始与AI助手对话，体验智能分类功能

## 📋 功能看板

### 🗓️ 日历
- 时间轴展示待办事项和会议提醒
- 支持年、月、日视图切换
- 拖拽添加/编辑事件

### ✅ 待办事项
- 任务清单管理
- 打勾标记完成状态
- 按时间、优先级排序

### 💡 灵感市集
- 创意想法收集
- 非结构化信息展示
- 标签分类和搜索

### 🔗 链接收集
- 网页链接整理
- 标签分类管理
- 一键打开链接

### 📸 相册
- 图片收藏浏览
- 缩略图查看
- 点赞评论功能

### 📁 文件收集
- 文档文件管理
- 类型筛选
- 关键词搜索

### 🔐 保密区
- 加密存储敏感信息
- 密码保护访问
- 高安全级别

## ⚙️ 配置指南

### API配置

应用支持两种AI服务提供商：

#### 阿里云百炼
1. 访问 [阿里云百炼控制台](https://dashscope.console.aliyun.com/)
2. 在"API-KEY管理"中创建新的API-KEY
3. 在设置页面选择"阿里云百炼"并输入API Key

#### OpenRouter
1. 访问 [OpenRouter](https://openrouter.ai)
2. 注册账号并在API Keys页面创建密钥
3. 在设置页面选择"OpenRouter"并输入API Key

### 模型选择

- **qwen-plus**: 平衡性能和成本，适合日常使用
- **qwen-max**: 最高性能，适合复杂任务
- **qwen-turbo**: 快速响应，适合简单任务

## 🏗️ 技术架构

### 后端技术栈
- **框架**: Flask 2.3.3
- **数据库**: SQLite3
- **认证**: Session-based
- **文件上传**: Werkzeug
- **HTTP客户端**: Requests

### 前端技术栈
- **样式**: Tailwind CSS
- **图标**: Font Awesome 6.0
- **交互**: 原生JavaScript
- **设计**: 响应式布局

### 项目结构
```
AIhacker/
├── app.py                 # Flask主应用
├── requirements.txt       # Python依赖
├── README.md             # 项目文档
├── src/
│   ├── data/
│   │   └── memomate.db  # SQLite数据库（自动创建）
│   ├── app.py           # Flask主应用
│   ├── run.py           # 应用启动文件
│   └── start.bat        # Windows启动脚本
├── templates/            # HTML模板
│   ├── base.html        # 基础模板
│   ├── index.html       # 主页面
│   ├── kanban.html      # 看板页面
│   ├── login.html       # 登录页面
│   ├── register.html    # 注册页面
│   └── config.html      # 配置页面
└── static/               # 静态文件
    ├── css/             # 样式文件
    ├── js/              # JavaScript文件
    └── uploads/         # 上传文件存储
```

## 🔧 开发指南

### 数据库结构

#### users表
- id: 用户ID
- username: 用户名
- password_hash: 密码哈希
- email: 邮箱
- created_at: 创建时间

#### content表
- id: 内容ID
- user_id: 用户ID
- title: 标题
- content: 内容
- content_type: 内容类型
- category: 分类
- tags: 标签（JSON）
- file_path: 文件路径
- is_encrypted: 是否加密
- created_at: 创建时间

#### config表
- user_id: 用户ID
- api_provider: API提供商
- api_key: API密钥
- text_model: 文本模型
- image_model: 图像模型

### API接口

- `POST /chat` - AI对话接口
- `GET /api/content/<category>` - 获取分类内容
- `GET /api/stats` - 获取统计数据
- `POST /upload` - 文件上传
- `GET /api/search` - 内容搜索
- `POST /config` - 保存配置

## 🎨 设计特色

### 颜色系统
- **主色**: #6366f1 (Indigo)
- **辅色**: #8b5cf6 (Purple)
- **渐变**: 135度线性渐变
- **背景**: 多层次渐变背景

### 交互动效
- 悬停效果
- 卡片阴影变化
- 平滑过渡动画
- 浮动动效

### 响应式设计
- 移动优先设计
- 弹性网格布局
- 自适应字体大小
- 触摸友好界面

## 🚀 部署指南

### 本地部署
```bash
python app.py
```

### 生产部署
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8888 app:app
```

### 环境变量
- `FLASK_ENV`: 运行环境（development/production）
- `SECRET_KEY`: Flask密钥
- `UPLOAD_FOLDER`: 文件上传目录

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🙏 致谢

- [Tailwind CSS](https://tailwindcss.com/) - 现代化CSS框架
- [Font Awesome](https://fontawesome.com/) - 图标库
- [Flask](https://flask.palletsprojects.com/) - Python Web框架
- [阿里云百炼](https://dashscope.aliyuncs.com/) - AI模型服务

---

💡 **提示**: 如有问题或建议，欢迎提交 Issue 或 Pull Request！
