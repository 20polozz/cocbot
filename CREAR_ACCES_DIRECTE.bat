@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYW=
for /f "delims=" %%i in ('where pyw 2^>nul') do if not defined PYW set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%i"
if not defined PYW (
  echo  No trobo Python. Instal-la-ho primer.
  pause
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0crear_acces.ps1" -Pyw "%PYW%"
