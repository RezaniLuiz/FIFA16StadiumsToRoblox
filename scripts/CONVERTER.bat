@echo off
setlocal
rem Usa o Python que ja vem dentro do Blender: nao precisa instalar nada.
set "BLENDER_EXE="
set "PY="
for /d %%B in ("%ProgramFiles%\Blender Foundation\Blender *") do (
  if exist "%%B\blender.exe" for /d %%V in ("%%B\*") do if exist "%%V\python\bin\python.exe" (
    set "BLENDER_EXE=%%B\blender.exe"
    set "PY=%%V\python\bin\python.exe"
  )
)
if not defined PY (
  echo Blender nao encontrado em "%ProgramFiles%\Blender Foundation".
  pause
  exit /b 1
)
"%PY%" -I "%~dp0converter.py" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
