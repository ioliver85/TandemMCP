# Contrato MCP

El cliente lanza un proceso local por `stdio`. Las herramientas se declaran de solo lectura y
devuelven objetos estructurados. Consultan únicamente los datos del almacén local configurado
por el operador. Las fechas de salida se expresan en UTC con formato RFC 3339.

| Herramienta | Entradas | Resultado |
| --- | --- | --- |
| `get_latest_glucose` | Ninguna. | `reading` con la última medición disponible o `null`, y `last_import_at`. |
| `get_glucose_history` | `start` y `end` con desfase explícito. `limit` entero entre 1 y 1000, con 250 por defecto. `cursor` opcional. | `readings` ordenadas de menor a mayor hora, `next_cursor` o `null`, y fechas extremas del historial. |
| `get_therapy_timeline` | `start`, `end`, `limit` y `cursor` con las reglas del historial de glucosa. `types` opcional con una lista no vacía de tipos distintos. Por defecto incluye `glucose`, `basal`, `bolus` y `carbs`. | `events` ordenados, `next_cursor` o `null`, y estado de importación por cada tipo solicitado. |
| `get_source_status` | Ninguna. | `source`, `first_measurement_at`, `latest_measurement_at`, `last_import_at`, `reading_count` y `data_types`. Las fechas ausentes son `null`. |

Cada lectura devuelve `measured_at`, `value`, `unit`, `status` y `source`. Las dos fechas
extremas del historial se llaman `first_measurement_at` y `latest_measurement_at`.

Cada evento de la cronología devuelve `type`, `occurred_at`, `source` y `data` con
los campos de su tipo según el [modelo](../data-model.md). Los eventos simultáneos se
ordenan con un criterio interno estable. Se incluyen eventos puntuales cuya hora esté
en el intervalo y basales con intervalo explícito que se solapen con él. Cada basal
mantiene la medida y el intervalo originales.

`data_types` devuelve por tipo el estado `imported`, `not_imported` o `unsupported`, el recuento
total y las fechas extremas. La cronología incluye este estado para los tipos solicitados.
Una lista vacía con estado `imported` indica que no hay registros almacenados en el
intervalo consultado.

El intervalo incluye `start` y excluye `end`. La duración máxima es de 30 días. Las páginas
sucesivas mantienen los mismos argumentos y usan el cursor de la última respuesta. Si una
importación incorpora registros entre páginas, el cursor caduca y el cliente puede reiniciar
la consulta. Un rango bien formado sin datos devuelve una lista vacía. Una fecha, un límite o
un cursor inválidos producen un error de herramienta.

La carga de archivos es un comando del operador. Las herramientas del agente carecen de
argumentos de rutas locales o credenciales.

Los tipos son glucose, basal, bolus, carbs, suspension, sleep, exercise, alert y site_change.
Los cinco últimos se pueden consultar para conocer su estado sin soporte. Cada clave de
data_types incluye status, count, first_at y latest_at, referidos a todo el historial por
hora del evento. El historial de glucosa también incluye data_types.glucose.
Un campo ausente se representa con null. La basal contiene kind (event o aggregate),
end_at y measures. Los carbohidratos indican grams, unit y time_kind. El bolo incluye
además food_units, correction_units, extended_units, extended_started_at,
extended_completed_at, extended_status, standard_percent, duration_minutes y carb_grams.
Los indicadores explícitos con umbral numérico conservan limit_value junto a value nulo.
La identidad de la bomba, las claves locales y los ID de origen quedan fuera de los resultados.
