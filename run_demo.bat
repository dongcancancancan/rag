@echo off
chcp 65001
echo ==========================================
echo       RAG Knowledge Base - 一键启动
echo ==========================================

echo.
echo [1/5] 检查环境...
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo 错误: 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b
)
where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo 错误: 未找到 npm，请先安装 Node.js
    pause
    exit /b
)

echo.
echo [2/5] 检测到本地 Weaviate (端口 10086)
echo       跳过 Docker 启动步骤...

echo.
echo [3/5] 安装/更新 后端依赖...
cd backend
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if %errorlevel% neq 0 (
    echo 后端依赖安装失败，请检查网络或配置
    pause
    exit /b
)

echo.
echo [4/5] 启动后端服务...
echo       (后端将在新窗口中运行，请勿关闭)
start "RAG Backend Service" cmd /k "python app/main.py"

echo.
echo [5/5] 启动前端服务...
cd ../fronted
echo       安装前端依赖...
call npm install
echo       安装 Tailwind CSS 兼容包...
call npm install -D tailwindcss@3.4.17 postcss autoprefixer
echo       清理可能的锁文件...
if exist node_modules\esbuild\lib\downloaded-@esbuild-win32-x64-esbuild.exe del /f /q node_modules\esbuild\lib\downloaded-@esbuild-win32-x64-esbuild.exe
echo       修复平台依赖 (防止 esbuild 报错)...
call npm rebuild esbuild
echo       启动前端页面...
call npm run dev

pause
