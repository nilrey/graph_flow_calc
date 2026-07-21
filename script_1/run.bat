@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0.."

echo Рабочая папка:
echo %CD%
echo.

python -m script_1.cn_reliability_001 a:2 m:0 ii:0 io:0 gd:5 cn:3 e:1 re:6 ep:0 ev:0 of:"%CD%\results"

set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo Скрипт завершился с ошибкой. Код: %EXIT_CODE%
) else (
    echo Скрипт успешно завершён.
)

pause
exit /b %EXIT_CODE%