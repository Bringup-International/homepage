@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
set BMS_SMTP_HOST=
set BMS_DATA=%USERPROFILE%\.bringup-local
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000 --insecure --noreload
pause
