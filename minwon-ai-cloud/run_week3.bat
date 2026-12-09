@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set OLL=ollama
where ollama > nul 2>&1 || set OLL="%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\week3.log
echo ===== pull bge-m3 ===== >> logs\week3.log
%OLL% pull bge-m3 > logs\pull_bge.log 2>&1
%OLL% list >> logs\week3.log 2>&1
echo ===== build_index ===== >> logs\week3.log
%PY% -m rag.build_index >> logs\week3.log 2>&1
echo ===== make_queries ===== >> logs\week3.log
%PY% -m rag.make_queries --n 150 >> logs\week3.log 2>&1
echo ===== eval ===== >> logs\week3.log
%PY% -m rag.eval_retrieval >> logs\week3.log 2>&1
echo [%date% %time%] DONE >> logs\week3.log
