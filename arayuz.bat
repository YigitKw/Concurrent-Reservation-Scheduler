@echo off
rem Web arayuzu sunucusunu baslatir (varsayilan port: 8000)
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
where python >nul 2>nul
if %errorlevel%==0 (
    python -m web.sunucu %*
) else (
    py -3 -m web.sunucu %*
)
exit /b %errorlevel%
