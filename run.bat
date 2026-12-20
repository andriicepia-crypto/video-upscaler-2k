@echo off
chcp 65001 >nul
echo === Starting the local video upscaler ===

REM Activate the virtual environment
call venv\Scripts\activate.bat

REM Check that ffmpeg is available (required for video processing)
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo.
    echo WARNING: ffmpeg was not found on the system!
    echo Please install ffmpeg: https://ffmpeg.org/download.html
    echo After installation, add it to the PATH environment variable.
    echo.
    pause
    exit /b 1
)

REM Launch the application
python app.py
pause
