@echo off
setlocal
cd /d "%~dp0"
set "PYEXE="
if exist "runtime\python-3.12-embed-amd64\python.exe" set "PYEXE=runtime\python-3.12-embed-amd64\python.exe"
if not defined PYEXE (
  where py >nul 2>&1
  if not errorlevel 1 set "PYEXE=py -3.12"
)
if not defined PYEXE if exist "E:\Python312\python.exe" set "PYEXE=E:\Python312\python.exe"
if not defined PYEXE set "PYEXE=python"

%PYEXE% "app\backup.py"
echo.
echo  Backup finished. Files are in the "backup" folder.
echo  Press any key to close.
pause >nul
