@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\week5_v2.log
%PY% -m rag.eval_draft_v2 >> logs\week5_v2.log 2>&1
echo [%date% %time%] DONE >> logs\week5_v2.log
