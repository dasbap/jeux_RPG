@echo off
setlocal
set "RPG_BLENDER=%~dp0..\.toolchains\blender-5.3.0-windows-x64\blender.exe"
if not exist "%RPG_BLENDER%" (
  echo Blender portable absent. Voir docs\BLENDER_MODELS.md.
  exit /b 1
)
"%RPG_BLENDER%" %*
