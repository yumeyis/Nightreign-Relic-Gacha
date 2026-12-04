@echo off
rem Developer launcher (needs Python 3.10+ installed). End users should use the portable release package.
cd /d "%~dp0"
if not exist ".venv-win\Scripts\python.exe" (
  echo First run: creating Python environment...
  py -3 -m venv .venv-win 2>nul || python -m venv .venv-win
  if not exist ".venv-win\Scripts\python.exe" (
    echo Python 3.10+ not found. Install it from https://www.python.org/downloads/ ^(check "Add to PATH"^)
    pause
    exit /b 1
  )
  ".venv-win\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
)
".venv-win\Scripts\python.exe" tools\relic_qt.py %*
if errorlevel 1 pause
