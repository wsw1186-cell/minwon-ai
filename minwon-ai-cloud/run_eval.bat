@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\eval.log
%PY% -m rag.eval_retrieval >> logs\eval.log 2>&1
echo [%date% %time%] DONE >> logs\eval.log
