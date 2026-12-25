@echo off
rem Double-click this file to start the Warehouse Robot Planner.
cd /d "%~dp0"

python -c "import sys, tkinter; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 (
    python app.py
    goto finished
)
py -3 -c "import sys, tkinter; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 (
    py -3 app.py
    goto finished
)

echo.
echo  This project needs Python 3.9 or newer, and it was not found.
echo.
echo  1. Download it from https://www.python.org/downloads/
echo  2. In the installer, tick "Add python.exe to PATH".
echo  3. Double-click run.bat again.
echo.
pause
exit /b 1

:finished
if errorlevel 1 (
    echo.
    echo  The program stopped because of the error shown above.
    pause
)
