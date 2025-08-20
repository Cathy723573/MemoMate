#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
记己人 MemoMate - 启动脚本
智能信息管理助手
"""

import os
import sys
import subprocess
import webbrowser
import time
from pathlib import Path

def check_python_version():
    """检查Python版本"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ 错误: 需要Python 3.8或更高版本")
        print(f"当前版本: {version.major}.{version.minor}.{version.micro}")
        sys.exit(1)
    else:
        print(f"✅ Python版本检查通过: {version.major}.{version.minor}.{version.micro}")

def install_dependencies():
    """安装依赖"""
    requirements_file = Path("requirements.txt")
    if not requirements_file.exists():
        print("❌ 错误: requirements.txt 文件不存在")
        sys.exit(1)
    
    print("📦 正在安装依赖...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ 依赖安装完成")
    except subprocess.CalledProcessError:
        print("❌ 依赖安装失败，请手动运行: pip install -r requirements.txt")
        sys.exit(1)

def check_app_file():
    """检查主应用文件"""
    app_file = Path("app.py")
    if not app_file.exists():
        print("❌ 错误: app.py 文件不存在")
        sys.exit(1)
    else:
        print("✅ 应用文件检查通过")

def create_directories():
    """创建必要的目录"""
    directories = [
        "static/uploads",
        "static/css",
        "static/js"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print("✅ 目录结构检查完成")

def start_application():
    """启动应用"""
    print("\n🚀 正在启动记己人 MemoMate...")
    print("=" * 50)
    print("💡 应用信息:")
    print("   名称: 记己人 MemoMate")
    print("   描述: 智能信息管理助手")
    print("   地址: http://localhost:8888")
    print("=" * 50)
    
    # 延时后自动打开浏览器
    def open_browser():
        time.sleep(2)
        try:
            webbrowser.open("http://localhost:8888")
            print("🌐 已自动打开浏览器")
        except:
            print("🌐 请手动打开浏览器访问: http://localhost:8888")
    
    import threading
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    # 启动Flask应用
    try:
        from app import app
        app.run(debug=True, host='0.0.0.0', port=8888, use_reloader=False)
    except ImportError:
        print("❌ 错误: 无法导入app模块")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 应用已停止")
    except Exception as e:
        print(f"❌ 应用启动失败: {e}")
        sys.exit(1)

def main():
    """主函数"""
    print("🧠 记己人 MemoMate - 智能信息管理助手")
    print("=" * 50)
    
    # 检查运行环境
    check_python_version()
    check_app_file()
    create_directories()
    
    # 询问是否安装依赖
    install_deps = input("\n📦 是否安装/更新依赖包? (y/N): ").lower().strip()
    if install_deps in ['y', 'yes', '是']:
        install_dependencies()
    
    # 启动应用
    start_application()

if __name__ == "__main__":
    main()
