@echo off
setlocal
cd /d "%~dp0..\apps/web"
set "VITE_AUTH_MODE=development"
call npm run dev -- --host 127.0.0.1
endlocal
