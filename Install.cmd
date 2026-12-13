@echo off
setlocal
pushd "%~dp0" || exit /b 1
where uv >nul 2>nul
if errorlevel 1 (
  echo Install uv first / Instala uv primero
  echo https://docs.astral.sh/uv/getting-started/installation/
  goto failed
)
echo Installing TandemMCP / Instalando TandemMCP
uv sync --locked --no-dev || goto failed
echo Checking synthetic data / Verificando datos ficticios
".venv\Scripts\python.exe" -c "import sys; print(sys.version.split()[0])" || goto failed
set "PATH=%CD%\.venv\Scripts;%PATH%"
".venv\Scripts\python.exe" examples\check_client.py >nul || goto failed
echo Ready. Copy this configuration into your local MCP client.
echo Listo. Copia esta configuracion en tu cliente MCP local.
".venv\Scripts\tandem-mcp.exe" config || goto failed
echo English / Ingles: uv run --locked tandem-mcp config --lang en
popd
if /I not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo Installation or test failed / Error de instalacion o prueba
popd
if /I not "%~1"=="--no-pause" pause
exit /b 1
