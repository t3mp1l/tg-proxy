# Bootstrap + запуск бота на Windows.
# Запускается из start.bat. Сам эскалирует UAC если нужна установка пакетов.

$ErrorActionPreference = 'Stop'
$OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# Репо = папка, где лежит этот скрипт
$Repo = $PSScriptRoot
if (-not $Repo) { $Repo = Split-Path -Parent $MyInvocation.MyCommand.Path }
Set-Location $Repo

function Info($msg) { Write-Host "[*] $msg" -ForegroundColor Cyan }
function Ok($msg)   { Write-Host "[+] $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "[!] $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "[x] $msg" -ForegroundColor Red; exit 1 }

function Have($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

function IsAdmin() {
    ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Path "pyproject.toml")) {
    Fail "pyproject.toml не найден в $Repo. start.bat должен лежать в корне репо."
}

# === 1. Проверка что нужно установить ===
$hasPy312 = $false
if (Have "py") {
    $v = (py -3.12 -c "print(1)" 2>&1) -join ""
    $hasPy312 = ($v -match "^1$")
}
$needPython = -not $hasPy312

$pgRoot = "C:\Program Files\PostgreSQL\16"
$needPostgres = -not (Test-Path "$pgRoot\bin\psql.exe")

# === 2. Self-elevate если нужна установка ===
if (($needPython -or $needPostgres) -and -not (IsAdmin)) {
    Info "Нужны права админа для установки пакетов. Перезапуск с UAC..."
    Start-Process powershell -Verb RunAs -ArgumentList `
        @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"")
    exit 0
}

if ($needPython -or $needPostgres) {
    if (-not (Have "winget")) {
        Fail "winget не найден. Установи 'App Installer' из Microsoft Store и запусти снова."
    }
}

# === 3. Python 3.12 ===
if ($needPython) {
    Info "Устанавливаю Python 3.12 через winget..."
    winget install -e --id Python.Python.3.12 `
        --accept-source-agreements --accept-package-agreements --silent
    if ($LASTEXITCODE -ne 0) { Warn "winget вернул $LASTEXITCODE — проверь что Python встал" }
} else {
    Ok "Python 3.12 уже установлен"
}

# === 4. PostgreSQL 16 (silent, superpassword=postgres) ===
if ($needPostgres) {
    Info "Устанавливаю PostgreSQL 16 (silent install, superuser=postgres, password=postgres)..."
    $pgArgs = '--unattendedmodeui none --mode unattended ' +
              '--superaccount postgres --superpassword postgres ' +
              '--servicename postgresql-x64-16 --servicepassword postgres ' +
              '--serverport 5432 --locale English'
    winget install -e --id PostgreSQL.PostgreSQL.16 `
        --accept-source-agreements --accept-package-agreements `
        --silent --override $pgArgs
    if ($LASTEXITCODE -ne 0) { Warn "winget PG вернул $LASTEXITCODE — проверь установку" }
} else {
    Ok "PostgreSQL 16 уже установлен"
}

# Обновляем PATH для текущей сессии (после свежих установок)
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
            [System.Environment]::GetEnvironmentVariable("Path", "User")

# === 5. venv + зависимости ===
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Info "Создаю .venv..."
    & py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { Fail "Не удалось создать venv" }
}

$venvPy  = Join-Path $Repo ".venv\Scripts\python.exe"
$venvPip = Join-Path $Repo ".venv\Scripts\pip.exe"

# Проверяем установлен ли пакет bot (editable install)
$installed = & $venvPy -c "import bot, sys; sys.exit(0)" 2>$null
if ($LASTEXITCODE -ne 0) {
    Info "Устанавливаю зависимости (pip install -e .[dev])..."
    & $venvPip install --disable-pip-version-check --quiet -e ".[dev]"
    if ($LASTEXITCODE -ne 0) { Fail "pip install упал" }
} else {
    Ok "Зависимости уже установлены"
}

# === 6. .env ===
if (-not (Test-Path ".env")) {
    Info "Создаю .env из .env.example..."
    Copy-Item ".env.example" ".env"

    Write-Host ""
    $token = Read-Host "BOT_TOKEN (получить у @BotFather)"
    $admin = Read-Host "ADMIN_IDS (твой Telegram user_id, узнать у @userinfobot)"

    $content = Get-Content ".env" -Raw
    $content = $content -replace '(?m)^BOT_TOKEN=.*',        "BOT_TOKEN=$token"
    $content = $content -replace '(?m)^ADMIN_IDS=.*',        "ADMIN_IDS=$admin"
    $content = $content -replace '(?m)^POSTGRES_USER=.*',    'POSTGRES_USER=postgres'
    $content = $content -replace '(?m)^POSTGRES_PASSWORD=.*','POSTGRES_PASSWORD=postgres'
    Set-Content ".env" -Value $content -Encoding UTF8 -NoNewline
    Ok ".env создан"
} else {
    Ok ".env уже есть — не трогаю"
}

# === 7. Ждём Postgres + создаём БД ===
$psql = "$pgRoot\bin\psql.exe"
if (-not (Test-Path $psql)) { Fail "psql не найден: $psql" }

$env:PGPASSWORD = "postgres"
Info "Жду Postgres..."
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    & $psql -U postgres -h localhost -d postgres -c "SELECT 1;" *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) {
    Fail "Не могу подключиться к Postgres (user=postgres, pass=postgres). Проверь сервис 'postgresql-x64-16'."
}
Ok "Postgres отвечает"

$exists = (& $psql -U postgres -h localhost -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='proxy_bot';") -join ""
if ($exists.Trim() -ne "1") {
    Info "Создаю БД proxy_bot..."
    & $psql -U postgres -h localhost -d postgres -c "CREATE DATABASE proxy_bot;" | Out-Null
    Ok "БД создана"
} else {
    Ok "БД proxy_bot уже есть"
}

# === 8. Миграции ===
Info "Alembic upgrade head..."
& $venvPy -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { Fail "Миграции упали" }

# === 9. Освобождаем порт 8080 (на случай если старый бот висит) ===
$busy = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
if ($busy) {
    Warn "Порт 8080 занят процессом PID=$($busy.OwningProcess) — убиваю"
    Stop-Process -Id $busy.OwningProcess -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

# === 10. Запуск ===
Write-Host ""
Ok "Всё готово. Запускаю бота. Ctrl+C — остановить."
Write-Host ""
& $venvPy -m bot.main
