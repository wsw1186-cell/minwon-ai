@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\detail.log
%PY% scripts\collect_detail.py --top-k 15 --per-agency 2200 --max-calls 8500 >> logs\detail.log 2>&1
echo [%date% %time%] DONE >> logs\detail.log
