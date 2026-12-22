@echo off
cd /d "%~dp0"

REM Hidden launch: no console window stays open.
REM For a completely console-free start double-click Start_Upscaler.vbs instead.
start "" "venv\Scripts\pythonw.exe" gui.py
exit
