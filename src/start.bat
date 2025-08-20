@echo off
chcp 65001 > nul
title 记己人 MemoMate - 智能信息管理助手

echo.
echo ========================================
echo 🧠 记己人 MemoMate
echo    智能信息管理助手
echo ========================================
echo.

echo 📦 检查Python环境...
python --version
if errorlevel 1 (
    echo ❌ 错误: 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo 📦 安装依赖包...
pip install -r requirements.txt
if errorlevel 1 (
    echo ❌ 警告: 依赖安装可能失败，但继续尝试启动...
)

echo.
echo 🚀 启动应用...
echo 请在浏览器中访问: http://localhost:8888
echo 按 Ctrl+C 停止应用
echo.

python app.py

echo.
echo 👋 应用已停止
pause
