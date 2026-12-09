@echo off
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
%PY% -m rag.user_test report > logs\week6_report.log 2>&1
echo 집계 완료: reports\week6_user_test.md
pause
