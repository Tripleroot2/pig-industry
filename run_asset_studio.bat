@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal
set PYTHONIOENCODING=utf-8
title 猪工业 素材工作室

rem ---- 1) 找一个能用的 Python ------------------------------------------
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py"
)
if not defined PY (
    echo.
    echo 没找到 Python。
    echo 请安装 Python 3.10 以上版本，安装时勾选 "Add Python to PATH"。
    echo 下载: https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

rem ---- 2) 编辑器需要 pygame（读写图片）+ tkinter（窗口） ---------------
rem call 是必要的：万一 python 解析到 .bat/.cmd 包装脚本，不加 call 会直接结束本脚本
call %PY% -c "import tkinter, pygame" >nul 2>nul
if errorlevel 1 (
    echo.
    echo 这个 Python 缺少运行素材工作室需要的组件：
    call %PY% -c "import tkinter" >nul 2>nul
    if errorlevel 1 echo    - tkinter   ^(重装 Python 时勾选 tcl/tk^)
    call %PY% -c "import pygame" >nul 2>nul
    if errorlevel 1 echo    - pygame    ^(运行: python -m pip install pygame^)
    echo.
    echo 游戏本体用的是同一个 Python，装好 pygame 游戏也能跑。
    pause
    exit /b 1
)

rem ---- 3) 启动；参数原样透传 -------------------------------------------
call %PY% tools\asset_studio.py %*
if errorlevel 1 (
    echo.
    echo 素材工作室异常退出，上面是错误信息。
    pause
    exit /b 1
)
exit /b 0
