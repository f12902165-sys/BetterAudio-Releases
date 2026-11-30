@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python scripts\publish.py --check
) else (
  py -3 scripts\publish.py --check
)
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Validation failed. Install Python 3.11+ if missing, or read the error above.
pause
exit /b %RC%
