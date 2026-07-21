@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0.."

echo Рабочая папка:
echo %CD%
echo.

python -m script_2.opcd_reliability_001 m:0 gd:3 cn:3 re:2 ep:0 ev:0 a:2 pn:4 of:"%CD%\results"

set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo Скрипт завершился с ошибкой. Код: %EXIT_CODE%
) else (
    echo Скрипт успешно завершён.
)

pause
exit /b %EXIT_CODE%