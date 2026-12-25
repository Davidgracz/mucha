@echo off
chcp 65001 >nul
title Mucha
cd /d "%~dp0"
.venv\Scripts\python.exe -X utf8 tools\start_local.py
pause
