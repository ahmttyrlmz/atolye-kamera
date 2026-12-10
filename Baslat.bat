@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto hata
)
if not exist ".venv\kuruldu" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto hata
  echo ok > ".venv\kuruldu"
)
".venv\Scripts\python.exe" prepare.py
if errorlevel 1 goto hata
choice /c AU /m "Onluk tipi: Askili (A) veya Uzun kollu (U)"
if errorlevel 2 (set "tip=uzun") else (set "tip=askili")
".venv\Scripts\python.exe" app.py --onluk "%tip%"
if errorlevel 1 goto hata
exit /b 0
:hata
echo Kurulum veya calisma sirasinda hata olustu. Yukaridaki mesaja bakin.
pause
exit /b 1
