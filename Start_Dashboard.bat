@echo off
setlocal
title Masarlens
cd /d "%~dp0"
if not exist "dashboard.py" goto missing

py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto launch_py
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if not errorlevel 1 goto launch_python

echo Python 3.11 or newer was not found.
echo Install Python from https://www.python.org/downloads/windows/
echo See docs\WINDOWS_SETUP.md for help. Then start this file again.
pause
exit /b 2

:missing
echo Extract the entire ZIP before starting the dashboard.
pause
exit /b 2

:launch_py
py -3 dashboard.py
goto finished

:launch_python
python dashboard.py

:finished
if not errorlevel 1 exit /b 0
echo The Masarlens dashboard stopped. See docs\WINDOWS_SETUP.md for troubleshooting.
pause
exit /b 1
