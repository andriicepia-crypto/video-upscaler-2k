@echo off
cd /d "%~dp0"
echo Starting the desktop interface...
start "" "venv\Scripts\pythonw.exe" gui.py
