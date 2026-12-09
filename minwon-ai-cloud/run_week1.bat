@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\run.log
echo ===== probe_detail ===== >> logs\run.log
%PY% scripts\probe_detail.py >> logs\run.log 2>&1
echo ===== collect ===== >> logs\run.log
%PY% scripts\collect_qna.py --start 20100101 --end 20261104 >> logs\run.log 2>&1
echo ===== build_dataset ===== >> logs\run.log
%PY% ml\build_dataset.py --top-k 15 --min-count 80 >> logs\run.log 2>&1
echo ===== baseline ===== >> logs\run.log
%PY% ml\baseline_tfidf.py >> logs\run.log 2>&1
echo [%date% %time%] DONE >> logs\run.log
