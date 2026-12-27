@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
set AGAIN=
title Canh bao te nga - DONG CUA SO NAY LA NGUNG GIAM SAT

if exist "data\setup_ok.json" if exist ".venv\Scripts\python.exe" goto run
call "%~dp0setup.bat" --no-pause
if errorlevel 1 goto failed

:run
".venv\Scripts\python.exe" -m app.main %* %AGAIN%
if %errorlevel%==0 exit /b 0
if %errorlevel%==1 goto failed
rem A native crash (driver, GPU) gives another code, often negative: keep watching.
echo Chuong trinh bi sap, tu chay lai sau 5 giay...
ping -n 6 127.0.0.1 >nul
set AGAIN=--no-browser
goto run

:failed
echo.
echo Chuong trinh da dung vi loi. Doc dong loi phia tren, hoac xem file data\app.log.
pause
exit /b 1
