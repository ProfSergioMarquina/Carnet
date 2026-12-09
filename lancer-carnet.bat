@echo off
rem Carnet : lance le serveur local (Python 3) puis ouvre le navigateur.
rem Laisser la fenetre ouverte pendant l utilisation ; Ctrl+C pour arreter.
setlocal
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
%PY% serveur.py %*
if errorlevel 1 (
  echo.
  echo Carnet n a pas pu demarrer. Python 3 est-il installe ? https://www.python.org/downloads/
  pause
)
