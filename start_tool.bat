@echo off
chcp 65001 >nul
title MP4 to Text Tool
echo Starting MP4 to Text Tool...
echo.
cd /d "%~dp0"
python mp4_to_text.py
if %errorlevel% neq 0 (
    echo.
    echo Failed. Please check if Python is installed.
    pause
)
