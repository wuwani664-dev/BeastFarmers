@echo off
rem Opens the BeastFarmers window (Windows asks for administrator rights: say yes)
cd /d "%~dp0scripts"
python BeastFarmers.py
if errorlevel 1 pause
