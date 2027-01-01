@echo off
setlocal
cd /d "%~dp0"
title Mini-MSA - feche esta janela para encerrar

rem Na primeira vez neste computador, prepara tudo (precisa de internet).
if exist ".venv\pronto.txt" goto abrir

echo Primeira vez neste computador: instalando. Pode levar alguns minutos.
if exist ".venv\Scripts\python.exe" goto instalar
where py >nul 2>nul
if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
if not exist ".venv\Scripts\python.exe" goto sem_python

:instalar
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto falhou
echo ok> ".venv\pronto.txt"

:abrir
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 pause
exit /b

:sem_python
echo.
echo O Python nao foi encontrado. Instale o Python 3.12 ou 3.13 (python.org) e abra este arquivo de novo.
pause
exit /b 1

:falhou
echo.
echo A instalacao nao terminou. Confira a internet (ou o bloqueio da rede da empresa) e abra este arquivo de novo.
echo O Python precisa ser 3.12 ou mais novo. O que esta instalado e:
".venv\Scripts\python.exe" --version
pause
exit /b 1
