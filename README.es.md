<img src="docs/assets/logo.svg" alt="" width="68" align="left">

# TandemMCP

[![CI](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml)
[![Python 3.12+](docs/assets/python.svg)](pyproject.toml)
[![0.7.0-beta.1](docs/assets/version.svg)](CHANGELOG.md)

[English](README.md) · **Español** · [Guía de importación](docs/import.es.md) · [Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Licencia MIT](LICENSE)

Consulta el historial de glucosa e insulina de tus exportaciones de Tandem Source mediante un servidor local de [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk). Por defecto, todas las herramientas son de solo lectura.

> ¿Qué glucosa, basales y bolos quedaron registrados ayer entre las 20:00 y las 23:00 en Madrid? Recorre todas las páginas y muéstrame una cronología conjunta en hora local.

Importa el **CSV o ZIP** de Tandem Source para consultar las lecturas y la insulina. Añade el **PDF en español** para ver perfiles, horarios y eventos de la bomba. Los datos se guardan en SQLite en tu equipo. El cliente MCP inicia el servidor por **stdio** sin credenciales del portal ni puertos de red.

> [!IMPORTANT]
> Proyecto independiente y sin afiliación con Tandem Diabetes Care. Trabaja con el historial importado y el diario local. Carece de monitorización en directo, control de la bomba y recomendaciones de dosis. Tu cliente de IA podría enviar los resultados a su proveedor. Revisa sus opciones de privacidad antes de conectar datos personales.

![Cronología sintética con glucosa, totales horarios de basal y dos bolos administrados](docs/assets/timeline.es.svg)

Puedes [recrear esta gráfica de tres horas](examples/render_demo.py) con `uv run --locked python examples/render_demo.py`. La gráfica usa un historial sintético aislado. La prueba de instalación utiliza otra cronología breve de cinco eventos.

## Análisis e informes

Puedes analizar hasta **366 días por periodo** con cuatro herramientas de historial y 18 de análisis. La [guía de análisis](docs/analysis.es.md) explica los filtros y cómo interpretar los huecos.

| Pregunta de ejemplo | Herramientas y datos |
| --- | --- |
| ¿Qué noches hubo bajadas? Compara las dos últimas semanas con las anteriores. | `analyze_overnight` y `compare_periods` con las lecturas del sensor. |
| ¿Cómo evolucionó la glucosa durante las cuatro horas posteriores a los bolos de comidas con arroz y con pasta? | `compare_meals` con `food` y `ref_food`. Indica el mismo periodo para ambos grupos. |
| ¿Cómo fue la glucosa durante el modo Ejercicio y en las dos horas posteriores? | Haz dos consultas a `get_glucose_metrics` con `pump_mode="exercise"`. Añade `mode_after_hours=2` a la segunda. |
| ¿Qué ajustes cambiaron entre dos informes de la bomba? | `get_pump_settings_history` y `compare_pump_settings` comparan las observaciones por perfil y tramo horario. |

### Diario de acontecimientos

En Windows, abre [Diario-TandemMCP.cmd](Diario-TandemMCP.cmd) tras importar el historial. Puedes anotar enfermedades, actividades y comidas. En **Comida con bolo**, elige un bolo con hidratos y añade **primer plato, segundo plato, postre y observaciones**. Cada campo es opcional y admite hasta 500 caracteres. La etiqueta breve se conserva por separado. En [Historial](docs/analysis.es.md#diario-de-acontecimientos) puedes buscar el texto y editar la entrada.

Los filtros de alimentos buscan en los tres platos y excluyen las observaciones. La hora de referencia es la del bolo. La hora de ingesta puede ser distinta.

Para [anotar desde el chat](docs/analysis.es.md#diario-desde-el-chat), genera la configuración con `tandem-mcp config --allow-diary-writes` o añade `--allow-diary-writes` a los argumentos de `serve` de un cliente de confianza. Vuelve a conectarlo. Los registros de la bomba y del sensor siguen protegidos. [AGENTS.md](AGENTS.md) contiene las instrucciones para los hilos de Codex del proyecto.

Los clientes MCP pueden leer los textos del diario y los nombres de los perfiles. Evita incluir datos identificativos.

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

1. En Tandem Source, elige **Cronología diaria → Exportar CSV**. Para incluir el contexto de la bomba, descarga también el PDF original en español (mg/dL) con **Resumen general, Cronograma diario y Configuración de la bomba**. Guarda los archivos fuera del repositorio.
2. Ejecuta el siguiente comando con la zona horaria del informe. En Windows también puedes abrir [Iniciar-TandemMCP.cmd](Iniciar-TandemMCP.cmd) con un doble clic para usar la hora de Madrid y activar el registro de actividad.
3. Guarda los archivos CSV, ZIP o PDF en `%USERPROFILE%\Downloads\TandemMCP`. El vigilante crea la carpeta y procesa cada archivo por separado. Comprueba el resultado de cada uno. `imported` indica que se ha importado, `duplicate` que ya se procesó y `rejected` que se rechazó. Deja la ventana abierta para nuevas descargas o pulsa Ctrl+C para terminar.

```sh
uv run --locked tandem-mcp watch --tz Europe/Madrid
```

**Si actualizas una base existente**, conserva la zona horaria original. Las versiones anteriores no la registraban. La primera importación aceptada que necesite una zona local fija su nombre IANA en esa base. Lee la [guía de actualización](docs/import.es.md#zona-horaria-y-actualizaciones) antes de importar.

Usa `--once` para hacer una sola pasada. Por defecto, un conflicto revierte el lote. Si dos exportaciones discrepan en un total basal horario, `--isolate-hourly` permite conservar el total anterior en los cálculos y registrar ambos valores en `basal_conflict`. Los análisis del intervalo muestran un aviso. Consulta la [guía de importación](docs/import.es.md) antes de usar esta opción.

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
| `get_therapy_timeline` | Incluye `glucose`, `basal`, `bolus` y `carbs` por defecto. Usa `types` para elegir registros del diario, ajustes y eventos de la bomba. |

Las dos consultas de historial aceptan fechas ISO con desfase explícito, incluyen el inicio y excluyen el final. Cada intervalo admite hasta **30 días**. Las horas se devuelven en UTC. Consulta los [ejemplos de consulta y paginación](docs/import.es.md#consultar-un-intervalo).

## Cobertura de los datos

| Exportación | Validación |
| --- | --- |
| España · ZIP de cinco CSV | Comprobación local con una exportación. Las pruebas sintéticas cubren estas cabeceras. |
| Inglés · archivos separados | Pruebas sintéticas basadas en referencias públicas. Falta confirmar otras regiones. |
| CSV conjunto | Formato experimental con datos sintéticos. |
| [PDF español en mg/dL](docs/import.es.md#pdf-de-tandem-source) | Informe combinado o solo de configuración con identificador de bomba. La lectura de gráficas depende del diseño del informe. |

**Tablas del PDF.** `settings` recoge los tramos de los perfiles, `pump_config` incluye horarios de sueño y alertas configuradas, y `pdf_summary` reúne promedios del periodo. El perfil activo corresponde al momento de la subida. La medianoche local representa la fecha de observación.

**Gráficas diarias.** Solicita `sleep`, `exercise`, `suspension`, `profile_change`, `manual_stop` o `maintenance` en la cronología. Son **estimaciones** que pueden omitir iconos superpuestos. Un cambio de perfil no identifica su nombre histórico. Un marcador de mantenimiento puede corresponder al cartucho o al sitio de infusión. Registra los cambios de equipo confirmados por separado. `alert` recoge avisos de MCG fuera de alcance cuando la hora impresa coincide con un único marcador gráfico.

Un intervalo vacío puede deberse a un hueco en el historial. **No sumes los totales horarios de suministro basal a las dosis basales individuales.** La [guía de formatos](docs/import.es.md#formatos-comprobados) explica cómo interpretar cada origen.

## Desarrollo

[Cómo contribuir](CONTRIBUTING.md#cómo-contribuir) · [Seguridad y privacidad](SECURITY.md#seguridad-y-privacidad) · [Contrato MCP](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Referencias de formatos](specs/001-tandem-glucose-mcp/research.md)

El proyecto usa el [SDK oficial de MCP para Python](https://github.com/modelcontextprotocol/python-sdk) y [GitHub Spec Kit](https://github.com/github/spec-kit). El código y las muestras sintéticas del repositorio son propios.
