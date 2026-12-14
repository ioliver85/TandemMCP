@echo off
setlocal
title TandemMCP - Local imports / Importacion local
if not exist "%~dp0.venv\Scripts\tandem-mcp.exe" (
  echo Run Install.cmd first / Ejecuta Install.cmd primero
  pause
  exit /b 1
)
echo Save CSV, ZIP or PDF files in Downloads\TandemMCP. Keep this window open.
echo Time zone / Zona horaria: Europe/Madrid
echo Guarda los CSV, ZIP o PDF en la carpeta TandemMCP de Descargas.
echo Manten esta ventana abierta. Pulsa Ctrl+C para terminar.
"%~dp0.venv\Scripts\tandem-mcp.exe" watch --tz Europe/Madrid --log
if errorlevel 1 pause
