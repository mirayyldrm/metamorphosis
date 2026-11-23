@echo off
rem ======================================================================
rem  Metamorphosis (COMP 4360) - one-click Windows build
rem  Double-click this file. It creates .venv, installs the pinned
rem  packages, builds dist\DIP_Midterm.exe and runs its self-test.
rem ======================================================================
setlocal
cd /d "%~dp0"
title Metamorphosis - Windows build
set "PYVER=3.14"
set "VENV_PY=.venv\Scripts\python.exe"

echo.
echo [1/6] Looking for Python %PYVER% (64-bit) via the py launcher...
py -%PYVER% -c "import struct, sys; sys.exit(0 if struct.calcsize('P') == 8 else 1)" >nul 2>&1
if errorlevel 1 goto :no_python
for /f "tokens=2" %%v in ('py -%PYVER% --version') do set "FOUND=%%v"
echo       Found Python %FOUND%.

echo.
echo [2/6] Preparing the virtual environment (.venv)...
if exist "%VENV_PY%" (
    "%VENV_PY%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 14) else 1)" >nul 2>&1
    if errorlevel 1 (
        echo       Existing .venv uses another Python version - recreating it.
        rmdir /s /q .venv
    )
)
if not exist "%VENV_PY%" py -%PYVER% -m venv .venv
if not exist "%VENV_PY%" goto :fail_venv

echo.
echo [3/6] Installing packages from requirements.txt (first run takes a few minutes)...
"%VENV_PY%" -m pip install --upgrade pip --quiet
if errorlevel 1 goto :fail_pip
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail_pip

echo.
echo [4/6] Building dist\DIP_Midterm.exe with PyInstaller...
"%VENV_PY%" -m PyInstaller DIP_Midterm.spec --noconfirm --clean
if errorlevel 1 goto :fail_build
if not exist "dist\DIP_Midterm.exe" goto :fail_build

echo.
echo [5/6] Running the self-test of the built exe (this can take ~30 s)...
if exist selftest_report.txt del selftest_report.txt
start "" /wait "dist\DIP_Midterm.exe" --selftest selftest_report.txt
set "SELFTEST=%errorlevel%"
if not exist selftest_report.txt goto :fail_selftest_missing

echo.
echo [6/6] Self-test report:
echo ----------------------------------------------------------------------
type selftest_report.txt
echo ----------------------------------------------------------------------
if not "%SELFTEST%"=="0" goto :fail_selftest
echo.
echo SUCCESS: dist\DIP_Midterm.exe is ready.
echo Please also open it once by double-clicking and try a sample image.
echo.
pause
exit /b 0

:no_python
echo.
echo ERROR: Python %PYVER% (64-bit) was not found.
echo   Install Python 3.14 (64-bit) from https://www.python.org/downloads/ - not 3.15.
echo   Keep "py launcher" ticked during setup, then run this file again.
goto :fail

:fail_venv
echo.
echo ERROR: Could not create the virtual environment in .venv
goto :fail

:fail_pip
echo.
echo ERROR: Installing the packages failed. Check the internet connection and the messages above.
goto :fail

:fail_build
echo.
echo ERROR: PyInstaller did not produce dist\DIP_Midterm.exe. See the messages above.
echo   Tip: if the error mentions the splash screen or Tcl/Tk, run:  set DIP_NO_SPLASH=1  then this file again.
goto :fail

:fail_selftest_missing
echo.
echo ERROR: The exe did not write selftest_report.txt (exit code %SELFTEST%).
echo   Try starting dist\DIP_Midterm.exe by double-clicking to see if it opens.
goto :fail

:fail_selftest
echo.
echo ERROR: The self-test reported failures (exit code %SELFTEST%). Send selftest_report.txt to Miray.
goto :fail

:fail
echo.
echo BUILD FAILED.
pause
exit /b 1
