@echo off
rem Kullanim:
rem   calistir.bat baslangic.json talepler.jsonl          > sonuclar.jsonl
rem   calistir.bat baslangic.json talepler.jsonl --canli  > gunluk.jsonl
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
where python >nul 2>nul
if %errorlevel%==0 (
    python -m rezervasyon %*
) else (
    py -3 -m rezervasyon %*
)
exit /b %errorlevel%
