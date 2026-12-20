@echo off
setlocal

set "PROJECT_DIR=%~dp0project"
set "HISTORY_DASHBOARD=%PROJECT_DIR%\reports\dashboard.html"
set "EXIT_CODE=0"
set "NO_PAUSE="

if /I "%~1"=="--check-python" goto :check_python
if /I "%~1"=="--run-once" (
  set "NO_PAUSE=1"
  goto :generate_report
)

echo.
echo Global Market Monitor
echo.
echo   [1] Fetch data, generate report, and open it
echo   [2] Open saved history
echo   [3] Exit
echo.
choice /c 123 /n /m "Select an option [1-3]: "

if errorlevel 4 (
  echo Failed to read menu selection.
  set "EXIT_CODE=1"
  goto :finish
)
if errorlevel 3 goto :exit
if errorlevel 2 goto :open_history
if errorlevel 1 goto :generate_report
goto :exit

:generate_report
call :resolve_python
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" goto :finish
cd /d "%PROJECT_DIR%"
if errorlevel 1 (
  echo Failed to open project directory: "%PROJECT_DIR%"
  set "EXIT_CODE=1"
  goto :finish
)

echo Starting market monitor...
set "RUN_MODE="
if defined NO_PAUSE set "RUN_MODE=--once"
%PYTHON_CMD% main.py %RUN_MODE%
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
  echo.
  echo main.py failed. Exit code: %EXIT_CODE%
)

if "%EXIT_CODE%"=="0" (
  echo.
  echo Report generation completed.
)

goto :finish

:check_python
call :resolve_python
if errorlevel 1 exit /b 1
%PYTHON_CMD% -c "import sys; print(sys.executable); print(sys.version.split()[0])"
exit /b %ERRORLEVEL%

:resolve_python
set "PYTHON_CMD="
if not defined GMM_PYTHON if exist "%PROJECT_DIR%\.runtime\python-path.txt" set /p "GMM_PYTHON="<"%PROJECT_DIR%\.runtime\python-path.txt"
if defined GMM_PYTHON goto :configured_python
py -3 -c "import pandas, yaml, scipy, yfinance, schedule" >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_CMD=py -3"
  exit /b 0
)
python -c "import pandas, yaml, scipy, yfinance, schedule" >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_CMD=python"
  exit /b 0
)
goto :python_missing

:configured_python
if not exist "%GMM_PYTHON%" goto :python_missing
"%GMM_PYTHON%" -c "import pandas, yaml, scipy, yfinance, schedule" >nul 2>nul
if errorlevel 1 goto :python_missing
set PYTHON_CMD="%GMM_PYTHON%"
exit /b 0

:python_missing
echo No usable Python runtime with the required libraries was found.
echo Set GMM_PYTHON or put the full python.exe path in project\.runtime\python-path.txt.
exit /b 1

:open_history
if not exist "%HISTORY_DASHBOARD%" (
  echo.
  echo No saved history dashboard was found.
  echo Select [1] first to generate a report.
  set "EXIT_CODE=1"
  goto :finish
)

echo.
echo Opening saved history in the default browser.
start "" "%HISTORY_DASHBOARD%"
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
  echo Failed to open: %HISTORY_DASHBOARD%
)

:finish
echo.
if not defined NO_PAUSE pause

:exit
endlocal & exit /b %EXIT_CODE%
