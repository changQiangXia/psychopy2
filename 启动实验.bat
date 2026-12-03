@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PYTHON_EXE="
if defined PSY_PYTHON set "PYTHON_EXE=%PSY_PYTHON%"
if not defined PYTHON_EXE if exist "%~dp0psy_python.txt" (
  set /p PYTHON_EXE=<"%~dp0psy_python.txt"
)
for %%P in (
  "%CONDA_PREFIX%\python.exe"
  "%USERPROFILE%\miniforge3\envs\psy\python.exe"
  "%USERPROFILE%\miniconda3\envs\psy\python.exe"
  "%USERPROFILE%\anaconda3\envs\psy\python.exe"
  "%LOCALAPPDATA%\miniforge3\envs\psy\python.exe"
  "%LOCALAPPDATA%\miniconda3\envs\psy\python.exe"
  "%LOCALAPPDATA%\anaconda3\envs\psy\python.exe"
  "%ProgramData%\miniforge3\envs\psy\python.exe"
  "%ProgramData%\miniconda3\envs\psy\python.exe"
  "%ProgramData%\anaconda3\envs\psy\python.exe"
) do (
  if not defined PYTHON_EXE if exist "%%~P" set "PYTHON_EXE=%%~P"
)

if not defined PYTHON_EXE (
  where mamba >nul 2>&1
  if not errorlevel 1 (
    mamba run -n psy python "%~dp0grad_cpt.py" %*
    if errorlevel 1 pause
    exit /b
  )
  echo ERROR: The psy environment was not found.
  echo Create it with: mamba create -n psy python=3.10 pip -y
  pause
  exit /b 1
)

"%PYTHON_EXE%" -c "import psychopy" >nul 2>&1
if errorlevel 1 (
  echo ERROR: PsychoPy is missing from the psy environment.
  echo Install dependencies with:
  echo "%PYTHON_EXE%" -m pip install -r requirements.txt
  pause
  exit /b 1
)

"%PYTHON_EXE%" "%~dp0grad_cpt.py" %*
if errorlevel 1 pause

endlocal
