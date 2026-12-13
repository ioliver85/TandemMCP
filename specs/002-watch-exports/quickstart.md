# Comprobación de la vigilancia local

En Windows, desde el directorio del proyecto, ejecutar con datos aislados

```powershell
uv run --locked pytest -q
uv run --locked ruff check src tests examples
uv run --locked ruff format --check src tests examples
```

La primera versión de la vigilancia añadió 20 pruebas a las 31 iniciales. El caso test_watch_while_mcp_running arranca un cliente MCP oficial por stdio, después el vigilante, y entrega un ZIP y un CSV en una carpeta temporal. Verifica seis eventos iniciales, la nueva lectura posterior y dos duplicados en una segunda pasada con el vigilante reiniciado.

Las pruebas de tests/test_watch.py incluyen migración de SQLite, archivos parciales y renombrados, reintentos, selecciones de serie, tiempos de Madrid, registro privado, ZIP con rutas inválidas, enlaces, tamaño excesivo, CRC erróneo, retroceso ante conflictos y recuperación. Los originales no se mueven. No se usaron datos personales. La ampliación de España se describe más abajo.

Para usarlo, consultar la [guía del operador](../../docs/import.es.md).

## Validación de la variante española

Se añadieron seis pruebas sintéticas en tests/test_spanish.py. El conjunto de esa versión superó las 57 pruebas.
Se verificaron los cinco perfiles por cabecera, los estados de bolo en español,
las horas de Madrid, la selección de serie y la exclusión de la glucosa ajena al MCG.
En una comprobación local separada se contrastaron filas y horas de un ZIP del operador
con los eventos de una base temporal, incluida la parte extendida de los bolos y los
intervalos de suministro basal. La segunda carga del mismo archivo mantuvo el historial.
La exportación y sus datos no se incluyen en el proyecto.
