@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
where %PY% >nul 2>nul || (echo. & echo  No tens Python instal-lat. & echo  Baixa-te-l de https://www.python.org/downloads/ i marca "Add python.exe to PATH". & echo. & pause & exit /b)
echo.
echo  Instal-lant el que necessita el bot... (pot trigar uns minuts)
echo.
%PY% -m pip install --upgrade pip -q
%PY% -m pip install -r requirements.txt -q
if exist "ia\model.pt" (
  echo  Has entrenat la IA: instal-lo el necessari per fer-la servir...
  %PY% -m pip install -r requirements-ia.txt -q
)
echo.
call "%~dp0CREAR_ACCES_DIRECTE.bat"
echo  Fet! Obre CocBot amb la icona de l escriptori (o COCBOT.bat).
echo.
pause
