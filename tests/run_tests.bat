@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Resolve project root regardless of the current working directory.
pushd "%~dp0.." || exit /b 1
set "PY=.venv\Scripts\python.exe"
if not exist ".venv\pyvenv.cfg" goto :missing_environment
if not exist "%PY%" goto :missing_environment
"%PY%" --version
if errorlevel 1 goto :failed

rem The exact interpreter and activation keep all subprocesses in the project environment.
if not exist ".venv\Scripts\activate.bat" goto :missing_environment
call ".venv\Scripts\activate.bat"
if errorlevel 1 goto :failed

:menu
echo.
echo =================================================
echo          INTELLIGENT INVENTORY DASHBOARD
echo                  TEST EXECUTION
echo =================================================
echo [1] Run All Tests (excludes Core Regression)
echo [2] Run Unit Tests (UT)
echo [3] Run Component Tests (CT)
echo [4] Run Component Integration Tests (CIT)
echo [5] Run UI Tests (UI)
echo [6] Run System Tests (ST)
echo [7] Run Core Regression Tests
echo [0] Exit
echo =================================================
choice /c 12345670 /n /m "Select an option: "
set "MENU_CHOICE=%ERRORLEVEL%"
if "%MENU_CHOICE%"=="8" goto :exit_menu
set "RUNNER="
if "%MENU_CHOICE%"=="1" set "RUNNER=all"
if "%MENU_CHOICE%"=="2" set "RUNNER=unit"
if "%MENU_CHOICE%"=="3" set "RUNNER=component"
if "%MENU_CHOICE%"=="4" set "RUNNER=cit"
if "%MENU_CHOICE%"=="5" set "RUNNER=ui"
if "%MENU_CHOICE%"=="6" set "RUNNER=system"
if "%MENU_CHOICE%"=="7" set "RUNNER=regression"
if not defined RUNNER goto :failed
goto :run

:run
echo.
"%PY%" -m tests.runners.run_%RUNNER%
set "RUN_EXIT=%ERRORLEVEL%"
echo.
if "%RUN_EXIT%"=="0" echo [OK] Test execution completed.
if not "%RUN_EXIT%"=="0" echo [ERROR] Test execution returned exit code %RUN_EXIT%.
echo Reports: tests\test_report
pause
goto :menu

:exit_menu
if not defined RUN_EXIT set "RUN_EXIT=0"
popd
exit /b %RUN_EXIT%

:missing_environment
echo [ERROR] Project .venv missing or incomplete. 1>&2
echo From the project root, run:
echo   python -m venv .venv
echo   .venv\Scripts\python.exe -m pip install -r tests/requirements-test.txt
goto :failed

:failed
pause
popd
exit /b 1
