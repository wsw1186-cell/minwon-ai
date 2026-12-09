@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
%PY% -m pip install -q streamlit > logs\app_install.log 2>&1
%PY% -m streamlit run app\streamlit_app.py > logs\app.log 2>&1
