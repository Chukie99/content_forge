@echo off
title Content Forge
cd /d "%~dp0"

set PYTHON=C:\Users\Betmen\miniconda3\envs\contentforge\python.exe

if not exist "%PYTHON%" (
    echo [ERROR] Python contentforge tidak ditemukan! Jalankan setup.bat dulu.
    pause
    exit /b 1
)

"%PYTHON%" main.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] App error. Code: %errorlevel%
    pause
)
