@echo off
setlocal
set "RPG_BLENDER=%~dp0.toolchains\blender-5.3.0-windows-x64\blender.exe"
set "RPG_BLEND=%~dp0projects\3d\rosee_diorama.blend"
if not exist "%RPG_BLEND%" set "RPG_BLEND=%~dp0projects\3d\sprite_pack.blend"
if not exist "%RPG_BLENDER%" (
  echo Blender portable absent. Voir docs\BLENDER_MODELS.md.
  pause
  exit /b 1
)
start "" "%RPG_BLENDER%" "%RPG_BLEND%"
