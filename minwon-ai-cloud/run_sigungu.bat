@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\sigungu.log
echo ===== collect sigungu ===== >> logs\sigungu.log
%PY% scripts\collect_detail.py --kind sigungu --max-calls 8500 >> logs\sigungu.log 2>&1
echo ===== build_index ===== >> logs\sigungu.log
%PY% -m rag.build_index >> logs\sigungu.log 2>&1
echo [%date% %time%] DONE >> logs\sigungu.log
