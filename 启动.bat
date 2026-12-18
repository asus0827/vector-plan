@echo off
rem One-click launcher: double-click this file to open the planner window.
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw -m wuwen
) else (
    python -m wuwen
    if errorlevel 1 pause
)
