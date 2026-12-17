@echo off
tasklist /FI "IMAGENAME eq pythonw.exe" 2>NUL | find /I /N "pythonw.exe">NUL
if "%ERRORLEVEL%"=="1" wscript.exe "C:\Users\ushav\OneDrive\Desktop\My_bot\ushas-bot-friend\start_bot_silent.vbs"
timeout /t 1 /nobreak >NUL
start msedge --app=http://127.0.0.1:8000
