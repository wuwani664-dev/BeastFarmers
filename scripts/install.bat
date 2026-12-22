@echo off
rem First time only: installs the Python packages
cd /d "%~dp0"
python -m pip install --disable-pip-version-check -r "%~dp0..\requirements.txt"
pause
