@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Resolve repository root from the launcher's own location.
pushd "%~dp0.."
if errorlevel 1 (
    echo ERROR: Unable to access the project root. 1>&2
    exit /b 1
)

set "PROJECT_VENV=%CD%\.venv"
if not exist "%PROJECT_VENV%\Scripts\python.exe" goto :missing_environment
if not exist "%PROJECT_VENV%\Scripts\activate.bat" goto :missing_environment

rem Reuse only the active environment belonging to this project.
if /i "%VIRTUAL_ENV%"=="%PROJECT_VENV%" goto :run
call "%PROJECT_VENV%\Scripts\activate.bat"
if errorlevel 1 goto :activation_failed

:run
"%PROJECT_VENV%\Scripts\python.exe" tests\run_regression.py
set "RESULT=%ERRORLEVEL%"
goto :finish

:missing_environment
echo ERROR: Project .venv is missing or incomplete. 1>&2
echo From the project root, run: 1>&2
echo   python -m venv .venv 1>&2
echo   .venv\Scripts\python.exe -m pip install -r requirements-test.txt 1>&2
set "RESULT=1"
goto :finish

:activation_failed
echo ERROR: Project .venv could not be activated. 1>&2
echo Recreate the environment if its Python installation has moved. 1>&2
set "RESULT=1"

:finish
popd
endlocal & exit /b %RESULT%
