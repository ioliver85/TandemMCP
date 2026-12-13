# TandemMCP

[English](README.md) · **Español** · [Guía de importación](docs/import.es.md) · [Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Licencia MIT](LICENSE)

Consulta el historial de glucosa e insulina de tus exportaciones de Tandem Source mediante un servidor local de [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) de solo lectura.

> ¿Qué glucosa, basales y bolos quedaron registrados ayer entre las 20:00 y las 23:00 en Madrid? Recorre todas las páginas y muéstrame una cronología conjunta en hora local.

Descarga un CSV o ZIP de Tandem Source. El importador guarda los registros en SQLite. Tu cliente MCP inicia TandemMCP por **stdio** y puede consultar ese historial con cuatro herramientas. El servidor funciona sin credenciales del portal y sin abrir puertos de red.

> [!IMPORTANT]
> Proyecto independiente y sin afiliación con Tandem Diabetes Care. Solo muestra el historial importado. Carece de monitorización en directo, control de la bomba y recomendaciones de dosis. Tu cliente de IA podría enviar los resultados a su proveedor. Revisa sus opciones de privacidad antes de conectar datos personales.

## Prueba con datos sintéticos

Instala [uv](https://docs.astral.sh/uv/getting-started/installation/), descarga o clona el repositorio y abre una terminal en la carpeta raíz. El proyecto requiere Python 3.12 o posterior y selecciona la versión 3.12 por defecto.

```sh
uv sync --locked
uv run --locked python examples/check_client.py
```

El [ejemplo](examples/check_client.py) importa dos veces el [CSV de prueba](tests/fixtures/tandem-synthetic.csv) en una base temporal e invoca las cuatro herramientas con el cliente MCP oficial de Python. La segunda importación añade cero registros. La cronología filtrada contiene estos cinco eventos, mostrados aquí en hora de Madrid.

| Hora | Evento | Datos registrados |
| --- | --- | --- |
| 20:00 | Glucosa del sensor | 126 mg/dL |
| 20:05 | Basal programada | 0,63 U/h |
| 20:05 | Bolo de comida cancelado | 2,4 U solicitadas y 1,8 U administradas |
| 20:05 | Corrección automática | 0,17 U solicitadas, administración desconocida |
| 20:10 | Glucosa del sensor | 118 mg/dL |

Los tres eventos de las 20:05 se conservan por separado. Una cantidad desconocida queda en `null`, incluso si se conoce la cantidad solicitada.

## Importar tus exportaciones

1. Descarga el informe desde **Cronología diaria → Exportar CSV** en Tandem Source. Guárdalo fuera del repositorio.
2. Ejecuta el siguiente comando con la zona horaria del informe. En Windows también puedes abrir [Iniciar-TandemMCP.cmd](Iniciar-TandemMCP.cmd) con un doble clic para usar la hora de Madrid y activar el registro de actividad.
3. Guarda el ZIP o CSV en `%USERPROFILE%\Downloads\TandemMCP`. El vigilante crea esa carpeta y comprueba también los archivos existentes. Espera a que aparezca `imported`. Deja la ventana abierta para nuevas descargas o pulsa Ctrl+C para terminar.

```sh
uv run --locked tandem-mcp watch --tz Europe/Madrid
```

Añade `--once` para hacer una sola pasada. Cada ZIP se procesa en una transacción. Los informes solapados pueden aportar lecturas antiguas. Si hay registros en conflicto, se revierte el lote. La [guía de importación](docs/import.es.md) explica cómo usar CSV individuales, seleccionar una bomba, comprobar formatos y resolver incidencias.

**Protege tus archivos.** SQLite almacena datos de salud sin cifrado propio. La base predeterminada es `%USERPROFILE%\AppData\Local\TandemMCP\history.sqlite3` en Windows y `~/TandemMCP/history.sqlite3` en otros sistemas. Protege las exportaciones originales, la base y sus copias.

## Conectar un cliente MCP

Elige un cliente compatible con servidores locales por stdio. Añade la entrada `tandem` de [mcp.example.json](mcp.example.json) a la configuración de servidores del cliente. Sustituye la ruta del ejemplo por la ruta absoluta del ejecutable de tu instalación.

```json
{
  "mcpServers": {
    "tandem": {
      "command": "D:\\src\\TandemMCP\\.venv\\Scripts\\tandem-mcp.exe",
      "args": ["serve"]
    }
  }
}
```

En PowerShell, ejecuta `(Resolve-Path .\.venv\Scripts\tandem-mcp.exe).Path` para localizarlo. En Linux y macOS, usa la ruta absoluta a `.venv/bin/tandem-mcp`. Si importaste con `--db`, indica la misma ruta en `["serve", "--db", "D:\\Datos\\historial.sqlite3"]`.

Recarga el cliente y pregunta **«¿Qué tipos de datos tengo importados y hasta cuándo?»**. Después prueba la pregunta del principio. El cliente inicia el servidor automáticamente. Los mensajes de la línea de comandos y las descripciones de las herramientas están en español.

| Herramienta | Resultado |
| --- | --- |
| `get_source_status` | Recuentos, fechas y estado por tipo, junto con la hora de la última importación. |
| `get_latest_glucose` | Última medición almacenada y hora de la última importación. |
| `get_glucose_history` | Lecturas del sensor en orden cronológico con sus unidades originales. |
| `get_therapy_timeline` | Cronología filtrada por `glucose`, `basal`, `bolus` o `carbs`. Por defecto incluye los cuatro tipos. |

Las consultas aceptan fechas ISO con desfase explícito, incluyen el inicio y excluyen el final. Cada intervalo admite hasta **30 días**. Las horas se devuelven en UTC. Consulta los [ejemplos de consulta y paginación](docs/import.es.md#consultar-un-intervalo).

## Cobertura de los datos

Se ha comprobado localmente el ZIP español de cinco CSV. Las pruebas utilizan datos sintéticos para esta variante, los formatos CSV en inglés y un CSV conjunto experimental. Las suspensiones, los modos Sueño y Ejercicio, las alertas y los cambios de equipo siguen sin soporte.

Un intervalo vacío puede deberse a un hueco en el historial. **No sumes los totales horarios de suministro basal a las dosis basales individuales.** La [guía de formatos](docs/import.es.md#formatos-comprobados) explica cómo interpretar cada origen.

## Desarrollo

[Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Seguridad y privacidad](SECURITY.md#seguridad-y-privacidad) · [Contrato MCP](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Referencias de formatos](specs/001-tandem-glucose-mcp/research.md)

El proyecto usa el [SDK oficial de MCP para Python](https://github.com/modelcontextprotocol/python-sdk) y [GitHub Spec Kit](https://github.com/github/spec-kit). El código y las muestras sintéticas del repositorio son propios.
