@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
title Cai dat phan mem canh bao te nga

".venv\Scripts\python.exe" -c "import pip" >nul 2>nul
if not errorlevel 1 goto install

set "PY="
call :try py -3.12
call :try py -3.13
call :try py -3.11
call :try python
if not defined PY goto nopython
echo Dang tao moi truong .venv ...
%PY% -m venv --clear .venv
if errorlevel 1 goto failed

:install
".venv\Scripts\python.exe" scripts\setup_env.py
if errorlevel 1 goto failed
echo.
echo CAI DAT XONG. Bam dup run.bat de chay.
if not "%~1"=="--no-pause" pause
exit /b 0

:nopython
echo Khong tim thay Python 3.11, 3.12 hoac 3.13 ban 64-bit.
echo Hay cai Python 3.12 tu https://www.python.org/downloads/ va tich o "Add python.exe to PATH".
echo Sau do bam dup setup.bat lai.
if not "%~1"=="--no-pause" pause
exit /b 1

:failed
echo.
echo CAI DAT CHUA XONG. Doc dong loi phia tren roi bam dup setup.bat lai, buoc da xong se duoc bo qua.
if not "%~1"=="--no-pause" pause
exit /b 1

:try
if defined PY exit /b 0
%* -c "import struct,sys; sys.exit(not (struct.calcsize('P')==8 and (3,11)<=sys.version_info[:2]<=(3,13)))" >nul 2>nul
if not errorlevel 1 set "PY=%*"
exit /b 0
