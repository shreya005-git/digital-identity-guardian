@echo off
setlocal
cd /d "%~dp0"
echo.
echo DIGITAL IDENTITY GUARDIAN - PERSON 1 DEMO
echo -----------------------------------------
where py >nul 2>&1
if %errorlevel% EQU 0 (
    set "PY=py -3"
) else (
    set "PY=python"
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating isolated Python environment...
    %PY% -m venv .venv
    if errorlevel 1 goto :ERROR
)
echo Installing required packages (only the first time)...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :ERROR
echo.
echo Launching browser demo at http://127.0.0.1:8765/
".venv\Scripts\python.exe" live_demo_server.py
if errorlevel 1 goto :ERROR
pause
exit /b 0
:ERROR
echo.
echo Could not launch the Python server. Read RUN_GUIDE.md.
echo You can still open OPEN_DEMO.html directly in any browser without Python.
pause
exit /b 1
