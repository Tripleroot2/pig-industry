@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv-new\Scripts\python.exe" (
  echo [!] 没找到虚拟环境，正在创建...
  python -m venv .venv-new || goto :fail
  echo [!] 正在安装依赖（首次较慢）...
  ".venv-new\Scripts\python.exe" -m pip install -e . || goto :fail
)

".venv-new\Scripts\python.exe" -m zhugongye %*
goto :eof

:fail
echo.
echo [x] 启动失败，请检查上面的报错。
pause