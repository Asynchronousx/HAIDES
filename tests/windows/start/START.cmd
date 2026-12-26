@echo off
rem The checks of the app's own parts on this PC. Everything runs inside this folder; nothing is installed.
cd /d "%~dp0"
title Checking the app's parts on this PC
if not exist "%~dp0python\python.exe" (
  echo This folder is not complete: copy the whole folder, not only this file.
  echo If it is still packed in a .zip file, unpack it first.
  pause
  exit /b 1
)
"%~dp0python\python.exe" -X utf8 -m tests.windows.pc "%~dp0report.md"
echo.
pause
