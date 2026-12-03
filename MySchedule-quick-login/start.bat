@echo off
rem MySchedule launcher for Windows: double-click this file, or run "start.bat" in a terminal.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 start.py %*
) else (
    python start.py %*
)
pause
