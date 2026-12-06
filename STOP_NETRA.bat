@echo off
cd /d d:\netra
docker info >nul 2>&1
if %errorlevel%==0 (
  docker compose down
) else (
  powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*uvicorn api.main:app*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
)
