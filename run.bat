@echo off
chcp 65001 >nul
setlocal
set "VENV=%USERPROFILE%\.game-translation\venv"
set "PY=%VENV%\Scripts\python.exe"
fc /b "%~dp0requirements.lock" "%VENV%\requirements.installed" >nul 2>&1 && goto :start

"%PY%" -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1 && goto :install
rem 3.12로 확인된 인터프리터로만 만든다. 버전이 틀린 venv는 새로 만든다.
py -3.12 -m venv --clear "%VENV%" 2>nul && goto :install
python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1 || goto :failed
python -m venv --clear "%VENV%" || goto :failed

:install
echo 필요한 파일을 설치합니다. 몇 분 걸릴 수 있습니다.
"%PY%" -m pip install --require-hashes --only-binary=:all: -r "%~dp0requirements.lock" || goto :failed
copy /y "%~dp0requirements.lock" "%VENV%\requirements.installed" >nul

:start
cd /d "%~dp0"
start "" "%VENV%\Scripts\pythonw.exe" -m gametrans
exit /b 0

:failed
echo 설치에 실패했습니다. Python 3.12와 인터넷 연결을 확인한 뒤 다시 실행해 주세요.
pause
exit /b 1
