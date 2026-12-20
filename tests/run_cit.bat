@echo off
rem Keep the project environment active in the invoking CMD session.
rem Resolve the project directory relative to this launcher.
pushd "%~dp0.."
if errorlevel 1 (
    echo [ERROR] Cannot access the project root. 1>&2
    exit /b 1
)

echo [INFO] Checking project virtual environment...
if not exist ".venv\pyvenv.cfg" goto :missing_environment
if not exist ".venv\Scripts\python.exe" goto :missing_environment

call :is_project_active
if "%ERRORLEVEL%"=="0" goto :already_active

echo [INFO] Project .venv is not active. Activating...
if not exist ".venv\Scripts\activate.bat" goto :missing_environment
call :reset_errorlevel
call ".venv\Scripts\activate.bat"
if not "%ERRORLEVEL%"=="0" goto :activation_failed

rem Confirm that activation selected this project's environment.
call :is_project_active
if not "%ERRORLEVEL%"=="0" goto :activation_failed
echo [OK] Project .venv activated successfully.
goto :verify_python

:already_active
echo [INFO] Project .venv is already active. Skipping activation.

:verify_python
rem Use the exact project interpreter, never a global PATH fallback.
".venv\Scripts\python.exe" --version
if not "%ERRORLEVEL%"=="0" goto :python_failed
echo [OK] Project .venv is ready.
echo [INFO] Starting Component Integration Test...
".venv\Scripts\python.exe" tests\run_cit.py
set "DASHBOARD_LAUNCH_EXIT=%ERRORLEVEL%"
if not "%DASHBOARD_LAUNCH_EXIT%"=="0" echo [ERROR] Component Integration Test exited with code %DASHBOARD_LAUNCH_EXIT%. 1>&2
popd
set "DASHBOARD_LAUNCH_EXIT=" & exit /b %DASHBOARD_LAUNCH_EXIT%

:missing_environment
echo [ERROR] Project .venv is missing or incomplete. Component Integration Test was not started. 1>&2
echo From the project root, run: 1>&2
echo   python -m venv .venv 1>&2
echo   .venv\Scripts\python.exe -m pip install -r tests/requirements-test.txt 1>&2
goto :failed

:activation_failed
echo [ERROR] Project .venv activation failed. Component Integration Test was not started. 1>&2
goto :failed

:python_failed
echo [ERROR] Project .venv Python could not run. Component Integration Test was not started. 1>&2
echo Check the Python installation and recreate .venv if its original Python has moved. 1>&2

:failed
popd
exit /b 1

:is_project_active
if not defined VIRTUAL_ENV exit /b 1
rem Normalize both paths to handle case and trailing separators.
for %%A in ("%VIRTUAL_ENV%\.") do for %%B in (".venv\.") do if /i "%%~fA"=="%%~fB" exit /b 0
exit /b 1

:reset_errorlevel
exit /b 0
