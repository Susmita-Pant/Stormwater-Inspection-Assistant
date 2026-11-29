@echo off
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0..\..\Six_Site_Builder_v5\stormwater_builder\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo No Python environment found. Read START_HERE.txt to create one.
  pause
  exit /b 1
)
title Stormwater Inspection Assistant - Final V5
"%PY%" -m streamlit run app.py
pause
