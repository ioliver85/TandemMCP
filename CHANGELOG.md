# Changelog / Historial de cambios

## 0.7.0-beta.1

**English** · Local cumulative beta covering the 0.2–0.7 roadmap. Adds 18 read-only tools for metrics, nights, meals, automatic boluses, settings, context, historical matching, recurring patterns and visit reports. Adds optional context and confirmed capillary imports, MCP Apps views and offline printable HTML. See [analysis and upgrades](docs/analysis.md). Existing databases remain readable.

**Español** · Beta local acumulativa del roadmap 0.2 a 0.7. Añade 18 consultas de métricas, noches, comidas, bolos automáticos, ajustes, contexto, antecedentes, patrones e informes. Incorpora importación opcional del diario y glucemia capilar confirmada, vistas MCP Apps y HTML imprimible. Consulta [análisis y actualización](docs/analysis.es.md). Conserva la lectura de las bases anteriores.

## 0.1.0-beta.1

**English** · First beta for read-only access to historical Tandem Source exports.

- Import CSV files and watch a local folder for CSV or ZIP downloads. Query glucose, basal insulin, boluses and linked carbohydrates through four MCP tools.
- Keep one time zone per database for timestamps without offsets. Reject conflicting batches. Check the chosen pump before interpreting other pumps' events and before treating a ZIP as a duplicate.
- Require EGV for the Spanish sensor format. Separate requested and delivered insulin and preserve hourly basal intervals.
- Choose English or Spanish with `--lang`. Generate the local client configuration with `tandem-mcp config`. Use [Install.cmd](Install.cmd) on Windows or follow the [installation guide](README.md).
- Existing histories need their original zone on upgrade. Read the [migration notes](docs/import.md#time-zones-and-upgrades). The Spanish five-file profile is the only one checked against an actual export. Other layouts have synthetic coverage.

**Español** · Primera beta de consulta del historial de Tandem Source en modo de solo lectura.

- Importa CSV o vigila una carpeta de descargas CSV y ZIP. Consulta glucosa, basales, bolos y carbohidratos asociados mediante cuatro herramientas MCP.
- Conserva una zona horaria por base para horas sin desfase. Rechaza lotes en conflicto. Comprueba la bomba antes de interpretar eventos de otras series o clasificar un ZIP como duplicado.
- Exige EGV en el formato español del sensor. Distingue insulina solicitada y administrada y conserva los intervalos de las basales horarias.
- Selecciona inglés o español con `--lang`. Genera la configuración local con `tandem-mcp config`. Usa [Install.cmd](Install.cmd) en Windows o sigue la [guía de instalación](README.es.md).
- Si actualizas, conserva la zona original y lee las [notas de migración](docs/import.es.md#zona-horaria-y-actualizaciones). Solo se ha contrastado el perfil español de cinco CSV con una exportación real. Las demás variantes se prueban con datos sintéticos.

### Packages / Paquetes

Git tag / Etiqueta Git · `v0.1.0-beta.1`

Python · `0.1.0b1`

Use the source ZIP for the scripts, lockfile, examples and guides. The wheel contains the CLI and server.

Usa el ZIP del proyecto para obtener los lanzadores, uv.lock, ejemplos y guías. El paquete wheel incluye los comandos y el servidor.
