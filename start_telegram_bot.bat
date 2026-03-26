@echo off
setlocal

set "BASE_DIR=%~dp0"
set "PYTHON_EXE=D:\Dev 2026\Fun\Ravenn\bot-env\Scripts\python.exe"
set "BOT_FILE=%BASE_DIR%telegram_bot.py"

if not exist "%PYTHON_EXE%" (
    echo [ERROR] Python executable not found:
    echo %PYTHON_EXE%
    pause
    exit /b 1
)

if not exist "%BOT_FILE%" (
    echo [ERROR] telegram_bot.py not found:
    echo %BOT_FILE%
    pause
    exit /b 1
)

pushd "%BASE_DIR%"
"%PYTHON_EXE%" "%BOT_FILE%"
set "EXIT_CODE=%ERRORLEVEL%"
popd

if not "%EXIT_CODE%"=="0" (
    echo.
    echo Bot exited with error code %EXIT_CODE%.
    pause
)

exit /b %EXIT_CODE%
