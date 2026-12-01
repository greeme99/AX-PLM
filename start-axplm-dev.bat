@echo off
setlocal EnableExtensions

set "AXPLM_ROOT=%~dp0"
set "AXPLM_API_DIR=%AXPLM_ROOT%apps/api"
set "AXPLM_WEB_DIR=%AXPLM_ROOT%apps/web"
set "AXPLM_PYTHON=%AXPLM_API_DIR%\.venv\Scripts\python.exe"
set "AXPLM_URL=http://127.0.0.1:5173"
set "AXPLM_CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"

echo [AX-PLM] Development environment startup

if not exist "%AXPLM_PYTHON%" (
  echo [ERROR] API virtual environment was not found:
  echo         %AXPLM_PYTHON%
  echo Create it with the API quick-start instructions in README.md.
  pause
  exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo [ERROR] npm was not found. Install Node.js 24 or later.
  pause
  exit /b 1
)

powershell -NoProfile -Command "if (Test-NetConnection 127.0.0.1 -Port 8000 -InformationLevel Quiet) { exit 0 } else { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [AX-PLM] Starting API at http://127.0.0.1:8000 ...
  start "AX-PLM API" /min cmd.exe /k call "%AXPLM_ROOT%scripts/run-api-dev.bat"
) else (
  echo [AX-PLM] API port 8000 is already running.
)

if not exist "%AXPLM_WEB_DIR%\node_modules\.bin\vite.cmd" (
  echo [AX-PLM] Installing Web dependencies for the first run...
  pushd "%AXPLM_WEB_DIR%"
  powershell -NoProfile -Command "$p=Start-Process -FilePath 'npm.cmd' -ArgumentList @('install','--no-audit','--no-fund','--fetch-timeout=15000','--fetch-retries=1') -NoNewWindow -PassThru; if (-not $p.WaitForExit(60000)) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; exit 124 }; exit $p.ExitCode"
  if errorlevel 1 (
    popd
    echo [ERROR] Web dependency installation failed.
    echo Check access to https://registry.npmjs.org or configure the approved corporate npm mirror.
    echo [AX-PLM] Opening the running API documentation as a fallback.
    powershell -NoProfile -Command "$ready=$false; 1..30 | ForEach-Object { try { $r=Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 1; if ($r.StatusCode -eq 200) { $ready=$true; break } } catch {}; Start-Sleep -Seconds 1 }; if (-not $ready) { exit 1 }"
    if exist "%AXPLM_CHROME%" start "" "%AXPLM_CHROME%" "http://127.0.0.1:8000/docs"
    powershell -NoProfile -Command "Start-Sleep -Seconds 5"
    exit /b 1
  )
  popd
)

powershell -NoProfile -Command "if (Test-NetConnection 127.0.0.1 -Port 5173 -InformationLevel Quiet) { exit 0 } else { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [AX-PLM] Starting Web at %AXPLM_URL% ...
  start "AX-PLM Web" /min cmd.exe /k call "%AXPLM_ROOT%scripts/run-web-dev.bat"
) else (
  echo [AX-PLM] Web port 5173 is already running.
)

echo [AX-PLM] Waiting for the Web server...
powershell -NoProfile -Command "$ready=$false; 1..60 | ForEach-Object { try { $r=Invoke-WebRequest -UseBasicParsing -Uri '%AXPLM_URL%' -TimeoutSec 1; if ($r.StatusCode -eq 200) { $ready=$true; break } } catch {}; Start-Sleep -Seconds 1 }; if (-not $ready) { exit 1 }"
if errorlevel 1 (
  echo [ERROR] Web server did not become ready within 60 seconds.
  echo Check the minimized AX-PLM API and AX-PLM Web windows.
  pause
  exit /b 1
)

if exist "%AXPLM_CHROME%" (
  echo [AX-PLM] Opening Google Chrome...
  start "" "%AXPLM_CHROME%" "%AXPLM_URL%"
) else (
  echo [WARN] Google Chrome was not found at the default path. Opening the default browser.
  start "" "%AXPLM_URL%"
)

echo [AX-PLM] Ready: %AXPLM_URL%
echo [AX-PLM] API docs: http://127.0.0.1:8000/docs
endlocal
exit /b 0
