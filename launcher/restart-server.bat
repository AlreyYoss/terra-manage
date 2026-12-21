@echo off
echo Restarting Terraform Generator server...

:: Kill any existing uvicorn on port 8765
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8765.*LISTENING"') do (
    echo Killing old server PID: %%a
    taskkill /PID %%a /F >nul 2>&1
)

:: Wait a moment for port to free up
timeout /t 1 /nobreak >nul

:: Start new server with auto-reload
cd /d D:\Codes\terraform-generator\backend
start /min "" "C:\Users\y60115361\AppData\Local\Programs\Python\Python313\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload

echo Server restarted with --reload (auto-refresh on code changes)
echo Listening on http://127.0.0.1:8765
timeout /t 2 /nobreak >nul
