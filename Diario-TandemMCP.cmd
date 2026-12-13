@echo off
setlocal
title TandemMCP - Diario
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Run Install.cmd first / Ejecuta Install.cmd primero
  pause
  exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -I -B -m tandem_mcp.diary_ui
if errorlevel 1 pause
