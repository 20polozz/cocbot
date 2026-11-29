@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
where %PY% >nul 2>nul || (echo. & echo  No tens Python instal-lat. & pause & exit /b)
echo.
echo  Preparant el que cal per entrenar la IA (el primer cop pot trigar)...
where nvidia-smi >nul 2>nul && (
  echo  Targeta NVIDIA trobada: instal-lo la versio rapida.
  %PY% -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121 -q
)
%PY% -m pip install -r requirements-ia.txt -q
%PY% ia_entrenar.py
