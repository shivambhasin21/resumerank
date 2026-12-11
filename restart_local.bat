@echo off
cd /d G:\projekte
rem Stop the old server on port 5000, then start the new one
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /R /C:":5000 .*LISTENING"') do taskkill /F /PID %%p >nul 2>&1
python -m pip install -r requirements.txt
python app.py
pause
