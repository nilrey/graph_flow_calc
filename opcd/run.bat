@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0.."

echo Рабочая папка:
echo %CD%
echo.

python -m opcd.opcd_bandwidth m:0 ii:0 io:0 pn:10 ev:0 ep:0 bl:10 bh:100 of:".\opcd_results\test"

set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo Скрипт завершился с ошибкой. Код: %EXIT_CODE%
) else (
    echo Скрипт успешно завершён.
)

pause
exit /b %EXIT_CODE%