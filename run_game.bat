@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pigindustry %*
if errorlevel 1 pause
