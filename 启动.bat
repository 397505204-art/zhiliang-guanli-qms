@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title QMS - Quality Management Workbench

set "PYEXE="
if exist "runtime\python-3.12-embed-amd64\python.exe" set "PYEXE=runtime\python-3.12-embed-amd64\python.exe"
if not defined PYEXE (
  where py >nul 2>&1
  if not errorlevel 1 set "PYEXE=py -3.12"
)
if not defined PYEXE if exist "E:\Python312\python.exe" set "PYEXE=E:\Python312\python.exe"
if not defined PYEXE set "PYEXE=python"

if not exist "data" mkdir "data"

echo.
echo  ==========================================================
echo    Quality Management Workbench (QMS) - Local Edition
echo    Starting local service, browser will open automatically.
echo    Keep this window open. Close it to stop the service.
echo  ==========================================================
echo.

%PYEXE% "app\server.py"

echo.
echo  Service stopped. Press any key to close this window.
pause >nul
