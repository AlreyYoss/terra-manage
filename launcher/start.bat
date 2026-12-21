@echo off
setlocal
rem Terraform Generator launcher wrapper.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
exit /b %ERRORLEVEL%