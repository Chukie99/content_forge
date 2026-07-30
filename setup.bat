@echo off
title Content Forge - Setup
echo ==========================================
echo   Content Forge - Setup (Pertama Kali)
echo ==========================================
echo.

set CONDA=C:\Users\Betmen\miniconda3\Scripts\conda.exe

if not exist "%CONDA%" (
    echo [ERROR] Conda tidak ditemukan!
    echo Install Miniconda: https://docs.conda.io/en/latest/miniconda.html
    pause
    exit /b 1
)

echo [1/3] Membuat environment Python 3.11...
"%CONDA%" create -n contentforge python=3.11 -y
if %errorlevel% neq 0 (
    echo [ERROR] Gagal membuat environment!
    pause
    exit /b 1
)

echo.
echo [2/3] Install PyTorch CPU...
call "%CONDA%" run -n contentforge --no-banner pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu

echo.
echo [3/3] Install dependencies...
call "%CONDA%" run -n contentforge --no-banner pip install -r requirements.txt

echo.
echo ==========================================
echo   Setup selesai! Jalankan run.bat
echo ==========================================
pause
