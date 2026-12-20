@echo off
chcp 65001 >nul
echo === Setting up the local video upscaler ===

REM 1. Create the Python virtual environment if it does not exist
if not exist "venv\" (
    echo Creating Python virtual environment...
    python -m venv venv
)

REM 2. Activate the environment
call venv\Scripts\activate.bat

REM 3. Install dependencies
echo Installing libraries (torch, gradio, etc.)...
python -m pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
pip install -r requirements.txt

REM 4. Clone the third-party repositories
if not exist "BasicSR" (
    echo Cloning BasicSR...
    git clone https://github.com/xinntao/BasicSR.git
) else (
    echo BasicSR is already installed.
)

if not exist "Real-ESRGAN" (
    echo Cloning Real-ESRGAN...
    git clone https://github.com/xinntao/Real-ESRGAN.git
) else (
    echo Real-ESRGAN is already installed.
)

REM 5. Fix version conflicts (version.py files)
echo Fixing version files...
(
echo __version__ = '1.4.2'
echo __gitsha__ = 'unknown'
) > BasicSR\basicsr\version.py

(
echo __version__ = '0.2.5.4'
echo __gitsha__ = 'unknown'
) > Real-ESRGAN\realesrgan\version.py

REM 6. Install Real-ESRGAN dependencies (without basicsr, torch is already installed)
echo Installing Real-ESRGAN dependencies...
powershell -Command "(Get-Content 'Real-ESRGAN\requirements.txt') | Where-Object { $_ -notmatch 'basicsr' } | Set-Content 'Real-ESRGAN\requirements.txt'"
pip install -r Real-ESRGAN\requirements.txt --no-deps
pip install facexlib gfpgan --no-deps

REM 7. Download the model
if not exist "Real-ESRGAN\weights\RealESRGAN_x4plus_anime_6B.pth" (
    echo Downloading the upscaler model (~17 MB)...
    mkdir Real-ESRGAN\weights
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth' -OutFile 'Real-ESRGAN\weights\RealESRGAN_x4plus_anime_6B.pth'"
) else (
    echo Model is already downloaded.
)

echo.
echo === Setup complete! Now run Start_Upscaler.bat ===
pause
