@echo off
rem First time only: installs the Python packages
cd /d "%~dp0"
python -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 12) else 1)"
if errorlevel 1 (
  echo This bot needs Python 3.12. Newer versions such as 3.13 or 3.14 do not work.
  echo Install Python 3.12, then run this file again. Your version:
  python --version
  pause
  exit /b 1
)
python -m pip install --disable-pip-version-check -r "%~dp0..\requirements.txt"
pause
