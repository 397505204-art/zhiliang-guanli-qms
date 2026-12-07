@echo off
setlocal
cd /d "%~dp0"
if not exist "data\server.pid" (
  echo  No running service found.
  echo  Press any key to close.
  pause >nul
  exit /b 0
)
set /p PID=<"data\server.pid"
echo  Stopping service, PID=%PID% ...
taskkill /PID %PID% /F >nul 2>&1
if errorlevel 1 (
  echo  Process not found. It may be already stopped.
) else (
  echo  Service stopped.
)
del /q "data\server.pid" >nul 2>&1
echo  Press any key to close.
pause >nul
