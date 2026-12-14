<img src="docs/assets/logo.svg" alt="" width="68" align="left">

# TandemMCP

[![CI](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml)
[![Python 3.12+](docs/assets/python.svg)](pyproject.toml)
[![0.7.0-beta.1](docs/assets/version.svg)](CHANGELOG.md)

[English](README.md) · **Español** · [Guía de importación](docs/import.es.md) · [Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Licencia MIT](LICENSE)

Consulta el historial de glucosa e insulina de tus exportaciones de Tandem Source mediante un servidor local de [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk). Por defecto, todas las herramientas son de solo lectura.

> ¿Qué glucosa, basales y bolos quedaron registrados ayer entre las 20:00 y las 23:00 en Madrid? Recorre todas las páginas y muéstrame una cronología conjunta en hora local.

Descarga un CSV o ZIP de Tandem Source. El importador guarda los registros en SQLite. Tu cliente MCP inicia TandemMCP por **stdio** y puede consultar ese historial con cuatro herramientas de historial y 18 de análisis. El servidor funciona sin credenciales del portal y sin abrir puertos de red.

> [!IMPORTANT]
> Proyecto independiente y sin afiliación con Tandem Diabetes Care. Trabaja con el historial importado y el diario local. Carece de monitorización en directo, control de la bomba y recomendaciones de dosis. Tu cliente de IA podría enviar los resultados a su proveedor. Revisa sus opciones de privacidad antes de conectar datos personales.

![Cronología sintética con glucosa, totales horarios de basal y dos bolos administrados](docs/assets/timeline.es.svg)

Puedes [recrear esta gráfica de tres horas](examples/render_demo.py) con `uv run --locked python examples/render_demo.py`. La gráfica usa un historial sintético aislado. La prueba de instalación utiliza otra cronología breve de cinco eventos.

## Análisis e informes

Para [anotar desde el chat](docs/analysis.es.md#diario-desde-el-chat), genera la configuración con `tandem-mcp config --allow-diary-writes` o añade `--allow-diary-writes` a los argumentos de `serve` de un cliente de confianza. Vuelve a conectarlo. Los registros de la bomba y del sensor siguen protegidos. [AGENTS.md](AGENTS.md) contiene las instrucciones para los hilos de Codex del proyecto.

En Windows abre [Diario-TandemMCP.cmd](Diario-TandemMCP.cmd) tras importar el historial. Puedes anotar una enfermedad de varios días, una franja de deporte o una comida con su bolo. En [Diario de acontecimientos](docs/analysis.es.md#diario-de-acontecimientos) tienes ejemplos de consultas y cómo cerrar un periodo abierto.

Pregunta «¿Qué noches de las últimas dos semanas tienen bajadas registradas? Compara con las dos anteriores y muestra las curvas y los huecos». Puedes analizar hasta 366 días por periodo, buscar antecedentes, revisar comidas y bolos automáticos e importar un diario y observaciones de ajustes. Consulta la [guía de análisis](docs/analysis.es.md) para ver los filtros, el tratamiento de datos incompletos y la actualización de historiales antiguos.

Ejecuta `uv run --locked python examples/analysis_demo.py` y abre `build/demo.html` para explorar un informe sintético e imprimirlo a PDF. Para usar esta beta tras una actualización, ejecuta `uv sync --locked` y reinicia el cliente MCP.

## Prueba con datos sintéticos

Instala [uv](https://docs.astral.sh/uv/getting-started/installation/), descarga o clona el repositorio y abre una terminal en la carpeta raíz. El proyecto requiere Python 3.12 o posterior y selecciona la versión 3.12 por defecto.

**Instalación rápida en Windows.** Con uv instalado, abre [Install.cmd](Install.cmd) con un doble clic. Instala las dependencias de ejecución, prueba las cuatro herramientas básicas con datos ficticios y muestra la configuración local del cliente. Funciona sin permisos de administrador ni cuenta de Tandem.

**Instalación desde la terminal** en Windows, Linux o macOS

```sh
uv sync --locked
uv run --locked python examples/check_client.py
```

El [ejemplo](examples/check_client.py) importa dos veces el [CSV de prueba](tests/fixtures/tandem-synthetic.csv) en una base temporal e invoca las cuatro herramientas básicas con el cliente MCP oficial de Python. La segunda importación añade cero registros. La cronología filtrada contiene estos cinco eventos, mostrados aquí en hora de Madrid.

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

**Si actualizas una base existente**, conserva la zona horaria original. Las versiones anteriores no la registraban. La primera importación aceptada que necesite una zona local fija su nombre IANA en esa base. Lee la [guía de actualización](docs/import.es.md#zona-horaria-y-actualizaciones) antes de importar.

Añade `--once` para hacer una sola pasada. Cada ZIP se procesa en una transacción. Los informes solapados pueden aportar lecturas antiguas. Si hay registros en conflicto, se revierte el lote. La [guía de importación](docs/import.es.md) explica cómo usar CSV individuales, seleccionar una bomba, comprobar formatos y resolver incidencias.

**Protege tus archivos.** SQLite almacena datos de salud sin cifrado propio. La base predeterminada es `%USERPROFILE%\AppData\Local\TandemMCP\history.sqlite3` en Windows y `~/TandemMCP/history.sqlite3` en otros sistemas. Protege las exportaciones originales, la base y sus copias.

## Conectar un cliente MCP

Elige un cliente compatible con servidores locales por stdio y ejecuta el siguiente comando en tu equipo.

```sh
uv run --locked tandem-mcp config --lang es
```

Añade la entrada `tandem` generada a la sección `mcpServers` de tu cliente. Conserva las demás entradas. Si importaste con `--db`, indica la misma opción en `config`. El resultado contiene tu ruta local. Mantenlo en privado. Puedes consultar la estructura JSON en el [ejemplo para Windows](mcp.example.json).

Recarga el cliente y pregunta **«¿Qué tipos de datos tengo importados y hasta cuándo?»** Después prueba la pregunta del principio. El cliente inicia el servidor automáticamente. Puedes usar `--lang es` o `--lang en` con cualquier comando. El idioma predeterminado es el español. Los nombres de los campos y las categorías originales se conservan.

| Herramienta | Resultado |
| --- | --- |
| `get_source_status` | Recuentos, fechas y estado por tipo, junto con la hora de la última importación. |
| `get_latest_glucose` | Última medición almacenada y hora de la última importación. |
| `get_glucose_history` | Lecturas del sensor en orden cronológico con sus unidades originales. |
| `get_therapy_timeline` | Cronología filtrada por `glucose`, `basal`, `bolus` o `carbs`. Por defecto incluye los cuatro tipos. |

Las dos consultas de historial aceptan fechas ISO con desfase explícito, incluyen el inicio y excluyen el final. Cada intervalo admite hasta **30 días**. Las horas se devuelven en UTC. Consulta los [ejemplos de consulta y paginación](docs/import.es.md#consultar-un-intervalo).

## Cobertura de los datos

| Exportación | Validación |
| --- | --- |
| España · ZIP de cinco CSV | Comprobación local con una exportación. Las pruebas sintéticas cubren estas cabeceras. |
| Inglés · archivos separados | Pruebas sintéticas basadas en referencias públicas. Falta confirmar otras regiones. |
| CSV conjunto | Formato experimental con datos sintéticos. |

Los cambios de equipo requieren anotaciones locales. El CSV no tiene soporte verificado para suspensiones, modos Sueño y Ejercicio ni alertas.

El vigilante también lee el [PDF combinado en español](docs/import.es.md#pdf-de-tandem-source) con los perfiles, los horarios de sueño y las gráficas diarias. Las franjas que se leen de las imágenes son estimaciones.

Un intervalo vacío puede deberse a un hueco en el historial. **No sumes los totales horarios de suministro basal a las dosis basales individuales.** La [guía de formatos](docs/import.es.md#formatos-comprobados) explica cómo interpretar cada origen.

## Desarrollo

[Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Seguridad y privacidad](SECURITY.md#seguridad-y-privacidad) · [Contrato MCP](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Referencias de formatos](specs/001-tandem-glucose-mcp/research.md)

El proyecto usa el [SDK oficial de MCP para Python](https://github.com/modelcontextprotocol/python-sdk) y [GitHub Spec Kit](https://github.com/github/spec-kit). El código y las muestras sintéticas del repositorio son propios.
