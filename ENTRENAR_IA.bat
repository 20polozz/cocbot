@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
where %PY% >nul 2>nul || (echo. & echo  No tens Python instal-lat. & echo  Baixa-te-l de https://www.python.org/downloads/ i marca "Add python.exe to PATH". & echo. & pause & exit /b)
echo.
echo  Instal-lant les eines d IA... (la primera vegada pot trigar 5-10 minuts)
echo.
%PY% -m pip install -r requirements-ia.txt
if errorlevel 1 (
  echo.
  echo  ERROR instal-lant les eines d IA. Envia una captura d aquesta finestra.
  %PY% --version
  pause
  exit /b
)
where nvidia-smi >nul 2>nul
if not errorlevel 1 (
  %PY% -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>nul
  if errorlevel 1 (
    echo.
    echo  Tens targeta NVIDIA: instal-lo la versio que la fa servir ^(uns 2-3 GB, pot trigar^)...
    for %%c in (cu130 cu129 cu128 cu126) do (
      %PY% -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" >nul 2>nul
      if errorlevel 1 %PY% -m pip install --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/%%c -q
    )
    %PY% -c "import torch; print('  Targeta grafica: ' + (torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NO DETECTADA, anira amb el processador'))"
  )
)
%PY% ia_entrenar.py
pause
