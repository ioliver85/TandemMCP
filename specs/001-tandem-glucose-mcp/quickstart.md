# Guía de validación de TandemMCP

Consulta las [instrucciones de instalación y conexión](../../README.es.md) y el [ejemplo JSON](../../mcp.example.json).

## Probar con datos sintéticos

1. Instalar el proyecto con `uv sync --locked` y ejecutar `uv run --locked pytest`.
   Para una verificación automática con la CLI instalada y el SDK, ejecutar
   `uv run --locked python examples/check_client.py`. La base de este ejemplo es temporal.
2. Desde PowerShell, importar un CSV sintético con registros de glucosa, basal y bolo,
   con la zona de sus fechas.

```powershell
uv run --locked tandem-mcp import-csv .\tests\fixtures\tandem-synthetic.csv --tz Europe/Madrid --db "$env:TEMP\tandem-mcp-test.sqlite3"
```

3. Configurar el cliente MCP para que inicie `uv run tandem-mcp serve --db <ruta-absoluta-al-almacén>`
   desde el proyecto. Usar la misma base que en el paso de importación.

Desde el cliente, pedir la última lectura, una cronología con páginas y el estado del
origen. Comparar el recuento, los valores y las fechas con el archivo. Pedir la misma
cronología filtrada por bolo. Verificar que se conserva la diferencia entre cantidad
solicitada y administrada, y que una tasa de basal se identifica en U/h. Volver a importar
el CSV y verificar que los recuentos por tipo permanecen iguales.

## Verificar la exportación de destino

Exportar desde **Cronología diaria → Exportar CSV** en Tandem Source. Hacer la prueba en el
equipo del titular. Para revisar el formato con otra persona, conservar la cabecera y unas filas
con identificadores, horas y valores sustituidos por datos ficticios. El formato de fecha,
los separadores y la unidad deben seguir representando los del original. [Guía personal de Tandem Source](https://assets.ctfassets.net/k5s5iz8jouwn/2DxqKVWWoh1d1NoLP46ICi/575929f26a8823f1b3cfdd60c4abc9e2/user-guide-tandem-source-personal-es-intl-aw1020567.pdf#page=14).

Revisar el total por tipo y una muestra de fechas, cantidades y estados en un intervalo conocido.
Si el CSV contiene columnas o formatos no admitidos, registrar las diferencias y validar
el nuevo formato con pruebas sintéticas antes de declararlo compatible.


## Resultado del 12 de diciembre de 2026

Windows, Python 3.12.15, mcp 2.3.0, uv 0.12.22. Las 31 pruebas sintéticas pasaron
en el directorio de instalación. Se verificaron también Ruff y la CLI con cliente
MCP por stdio. El ejemplo importó dos MCG, una basal, dos bolos y un evento de
carbohidratos. La repetición añadió cero. La consulta de 20 a 23 horas de Madrid
del 11 de diciembre de 2026, filtrada a MCG, basal y bolo, produjo cinco eventos.
La tasa programada fue 0,63 U/h y el bolo cancelado registró 2,4 U solicitadas y
1,8 U administradas. El segundo bolo dejó la administración en null.

| Criterio | Evidencia |
| --- | --- |
| SC-001 | tests/test_mcp_stdio.py y examples/check_client.py comprueban filtros, orden, páginas y solapamiento horario. |
| SC-002 | tests/test_store.py comprueba reimportación, conflictos y registros tardíos. |
| SC-003 | tests/test_dates.py y tests/test_source_csv.py verifican zonas, unidades y valores sintéticos. Para España, véanse [las pruebas adicionales](../002-watch-exports/quickstart.md). |
| SC-004 | tests/test_mcp_stdio.py distingue base ausente, dato histórico, hueco y formato sin soporte. |
| SC-005 | tests/test_source_csv.py y tests/test_mcp_stdio.py verifican dosis, tasas, agregados, estados, porción extendida y cantidades desconocidas. |

Los perfiles comprobados figuran en la [guía de formatos](../../docs/import.es.md). En estas pruebas sintéticas no se usaron datos personales,
credenciales ni conexiones a la plataforma.
