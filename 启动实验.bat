@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PYTHON_EXE="
for %%P in (
  "%USERPROFILE%\miniforge3\envs\psy\python.exe"
  "%USERPROFILE%\miniconda3\envs\psy\python.exe"
  "%USERPROFILE%\anaconda3\envs\psy\python.exe"
  "D:\App\anaconda\anaconda\envs\psy\python.exe"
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
  echo 未找到 psy 环境。
  echo 请先运行：mamba create -n psy python=3.10 pip -y
  pause
  exit /b 1
)

"%PYTHON_EXE%" -c "import psychopy" >nul 2>&1
if errorlevel 1 (
  echo psy 环境缺少依赖。
  echo 请运行："%PYTHON_EXE%" -m pip install -r requirements.txt
  pause
  exit /b 1
)

"%PYTHON_EXE%" "%~dp0grad_cpt.py" %*
if errorlevel 1 pause

endlocal
