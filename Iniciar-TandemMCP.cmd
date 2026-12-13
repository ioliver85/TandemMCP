@echo off
setlocal
title TandemMCP - Importacion local
echo Guarda los CSV o ZIP en la carpeta TandemMCP de Descargas.
echo Manten esta ventana abierta. Pulsa Ctrl+C para terminar.
"%~dp0.venv\Scripts\tandem-mcp.exe" watch --tz Europe/Madrid --log
if errorlevel 1 pause
