@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0.."

echo Рабочая папка:
echo %CD%
echo.

python -m mpcd_ch.mpcd_ch_bandwidth a:1 m:1 ii:0 io:0 of:".\mpcd_ch_results\test"

set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo Скрипт завершился с ошибкой. Код: %EXIT_CODE%
) else (
    echo Скрипт успешно завершён.
)

pause
exit /b %EXIT_CODE%