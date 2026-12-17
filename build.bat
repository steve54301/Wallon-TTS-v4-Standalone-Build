@echo off
setlocal
cd /d "%~dp0"
title Wallon TTS v4 - build standalone app

echo ==========================================================
echo   Builds a standalone Wallon TTS that runs on any Windows
echo   PC without Python. Needs Python only on THIS machine.
echo   Downloads about 1.5 GB; takes 10-25 minutes.
echo ==========================================================
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
    echo Python was not found. Install Python 3.10-3.12 from python.org
    echo and tick "Add python.exe to PATH". Then run this again.
    pause & exit /b 1
)

if not exist buildenv\Scripts\python.exe (
    %PY% -m venv buildenv || goto :fail
)
call buildenv\Scripts\activate.bat
python -m pip install --upgrade pip

rem CPU-only PyTorch: much smaller, and works on every PC.
pip install torch --index-url https://download.pytorch.org/whl/cpu || goto :fail
pip install scipy numpy unidecode phonemizer inflect huggingface_hub pyinstaller || goto :fail

echo.
echo Packaging the app...
pyinstaller --noconfirm --clean WallonTTS.spec || goto :fail

echo.
echo Adding the Kelly Biers converter and the Walloon voice...
xcopy /e /i /y tools "dist\WallonTTS\tools" >nul || goto :fail
set "WALLOON_MODELS=%~dp0dist\WallonTTS\models"
python setup_models.py || goto :fail
copy /y README.txt "dist\WallonTTS\README.txt" >nul

echo.
echo Testing the finished app...
dist\WallonTTS\wallon-speak.exe "vatche" -o "%TEMP%\wallon_test.wav" || goto :fail

echo.
echo ==========================================================
echo   Done! The finished app is in:
echo     %~dp0dist\WallonTTS
echo   Run WallonTTS.exe there. Copy that whole folder to any
echo   Windows PC (USB stick, zip) - no Python or internet needed.
echo ==========================================================
explorer "%~dp0dist\WallonTTS"
pause
exit /b 0

:fail
echo.
echo Build failed - see the messages above. Run build.bat again to retry;
echo finished downloads are kept.
pause
exit /b 1
