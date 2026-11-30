@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python -m pigindustry %*
if not errorlevel 1 exit /b 0
echo.
echo ==========================================================
echo 游戏异常退出。
echo 查看 logs 目录里最新的 crash-*.txt，或运行：
echo     python -m pigindustry --report
set "LATEST="
if exist "logs" for /f "delims=" %%f in ('dir /b /o-d "logs\crash-*.txt" 2^>nul') do if not defined LATEST set "LATEST=%%f"
if defined LATEST (echo 最新报告: logs\%LATEST%) else (echo 还没有崩溃报告。)
echo ==========================================================
pause
