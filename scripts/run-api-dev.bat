@echo off
setlocal
cd /d "%~dp0..\apps\api"
set "AXPLM_AUTO_CREATE_SCHEMA=true"
set "AXPLM_AUTH_MODE=development"
".\.venv\Scripts\python.exe" -m uvicorn axplm.main:app --reload --host 127.0.0.1 --port 8000
endlocal
