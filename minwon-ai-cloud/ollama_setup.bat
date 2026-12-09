@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
set OLL=ollama
where ollama > nul 2>&1 || set OLL="%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo [%date% %time%] start > logs\ollama.log
%OLL% --version >> logs\ollama.log 2>&1
echo ===== pull ===== >> logs\ollama.log
%OLL% pull exaone3.5:2.4b >> logs\ollama.log 2>&1
%OLL% list >> logs\ollama.log 2>&1
echo ===== smoke test ===== >> logs\ollama.log
%PY% scripts\llm_smoke.py >> logs\ollama.log 2>&1
echo [%date% %time%] DONE >> logs\ollama.log
