@echo off
cd /d "%~dp0"

REM Stop only the process running gui.py (other pythonw apps are left untouched).
REM For a console-free stop double-click Stop_Upscaler.vbs instead.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$found=$false; Get-Process pythonw -ErrorAction SilentlyContinue | ForEach-Object { $cmd=(Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $_.Id)).CommandLine; if ($cmd -like '*gui.py*') { Stop-Process -Id $_.Id -Force; $found=$true } }; if ($found) { Write-Host 'Upscaler stopped.' } else { Write-Host 'No running instance found.' }"
exit /b
