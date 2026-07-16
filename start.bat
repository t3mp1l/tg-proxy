@echo off
REM Одноклик-запуск бота на Windows.
REM Первый запуск: ставит Python 3.12 + PostgreSQL 16 (через winget), venv, deps, .env, БД, миграции.
REM Последующие запуски: сразу запускает бота.
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
if errorlevel 1 (
    echo.
    echo [!] Скрипт завершился с ошибкой. Смотри сообщения выше.
)
pause
