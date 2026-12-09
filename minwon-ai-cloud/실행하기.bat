@echo off
chcp 65001 > nul
cd /d "%~dp0"
python --version > nul 2> nul
if errorlevel 1 goto nopython
if exist ".venv\installed.ok" goto run
echo [1/2] 처음 실행입니다. 가상환경을 만들고 패키지를 설치합니다. 약 2~5분 걸립니다.
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto venvfail
.venv\Scripts\python.exe -m pip install --upgrade pip -q
.venv\Scripts\python.exe -m pip install -r requirements.txt -q
if errorlevel 1 goto pipfail
echo ok> ".venv\installed.ok"
:run
echo [2/2] 민원도우미 AI를 실행합니다. 잠시 후 브라우저가 열립니다. 종료하려면 이 창을 닫으세요.
echo       처음 화면이 뜰 때 모델 준비로 30초 정도 걸립니다.
echo.| .venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
pause
exit /b
:nopython
echo Python 3.10 이상이 필요합니다. https://www.python.org/downloads/ 에서 설치할 때
echo "Add python.exe to PATH" 를 체크한 뒤 다시 실행해 주세요.
pause
exit /b
:venvfail
echo 가상환경(.venv)을 만들지 못했습니다. Python 설치 상태를 확인한 뒤 다시 실행해 주세요.
pause
exit /b
:pipfail
echo 패키지 설치에 실패했습니다. 인터넷 연결을 확인한 뒤 이 파일을 다시 실행해 주세요.
pause
