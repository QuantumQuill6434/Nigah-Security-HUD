@echo off
echo =================================================================
echo   AI Anti-Theft Security System One-Click Installer (Windows)
echo =================================================================
echo.

:: Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not added to your system PATH.
    echo Please install Python 3.10+ (and check "Add Python to PATH") and try again.
    echo Download: https://www.python.org/downloads/
    pause
    exit /b
)

echo [+] Python found.
echo.

:: Upgrade Pip
echo Upgrading pip...
python -m pip install --upgrade pip

echo.
:: Install build prerequisites for CMake/dlib
echo Installing build dependencies...
pip install cmake

echo.
:: Install Main Requirements
echo Installing requirements (this might take a few minutes)...
pip install -r requirements.txt

if %errorlevel% neq 0 (
    echo.
    echo [WARNING] Some installations failed. If 'face-recognition' or 'dlib' failed,
    echo you may need the Visual Studio C++ Build Tools installed on your system.
    echo Get it here: https://visualstudio.microsoft.com/visual-cpp-build-tools/
    echo Select "Desktop development with C++" during installation.
) else (
    echo.
    echo [+] All libraries installed successfully!
)

echo.
echo =================================================================
echo   Setup Complete!
echo =================================================================
echo.
echo Please ensure Ollama is installed and running locally:
echo 1. Download Ollama from: https://ollama.com
echo 2. Open terminal/cmd and run:
echo    ollama pull llama3.2
echo.
echo To launch the system:
echo    python security_system.py
echo.
pause
