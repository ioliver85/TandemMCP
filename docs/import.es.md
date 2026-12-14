# Importar y consultar el historial

[English](import.md) · [Volver a TandemMCP](../README.es.md)

## Importar descargas automáticamente

1. Abre [Iniciar-TandemMCP.cmd](../Iniciar-TandemMCP.cmd) con doble clic. Al iniciarse crea la carpeta `%USERPROFILE%\Downloads\TandemMCP` si falta y usa `Europe/Madrid`.
2. Guarda en esa carpeta el CSV o ZIP que descargues desde **Cronología diaria → Exportar CSV**. La descarga de Tandem Source sigue siendo manual. Usa una carpeta exclusiva para tu historial.
3. Deja abierta la ventana del vigilante. Al aparecer `imported`, consulta `get_source_status` en tu cliente MCP. Los datos se leen desde la misma SQLite, incluso si el servidor ya estaba abierto. Para detener la vigilancia, pulsa Ctrl+C.

El lanzador no se instala como servicio ni modifica el inicio de Windows. Si ya hay archivos cuando lo abres, también los comprueba. Revisa solo el nivel superior cada cinco segundos y exige diez segundos sin cambios antes de leer. Ignora archivos ocultos por prefijo de punto, temporales con prefijo ~, enlaces y extensiones parciales. Si el navegador escribe directamente al CSV y se detiene durante más tiempo, aumenta `--settle` o mueve el archivo a la carpeta al terminar.

Para otra carpeta, otra base o varias bombas utiliza PowerShell en el directorio del proyecto. Sustituye la carpeta por una que ya exista y la serie por la elegida. Omite `--series` para un informe con una sola bomba.

```powershell
uv run --locked tandem-mcp watch "D:\Informes\Tandem" --tz Europe/Madrid --series "SERIE_ELEGIDA" --log
```

- Sin carpeta explícita se usa `%USERPROFILE%\Downloads\TandemMCP`. Configura `--db` con el mismo archivo que usa el servidor si cambias la base. Ajusta `--interval` y `--settle` en segundos. Con `--once` se hace una pasada tras la espera y se sale.
- Cada CSV suelto es un lote. Para confirmar o rechazar juntos varios CSV relacionados, guárdalos en un ZIP. Los originales permanecen en la carpeta. Se leen en memoria los CSV del ZIP, incluso en subcarpetas, salvo `BG.csv` y `*-BG.csv` de glucemia capilar. Un archivo dañado o en conflicto no bloquea la siguiente descarga.
- Se aceptan ZIP sin compresión o con Deflate, hasta 128 entradas y 32 MiB tanto de descarga como de contenido descomprimido. Se rechazan ZIP cifrados, anidados o con rutas no seguras. Las variantes CSV admitidas son las mismas que en la importación manual.
- La huella SHA-256 de una descarga aceptada queda en la misma transacción de SQLite. Una copia idéntica da `duplicate` incluso tras reiniciar. Un informe diferente con registros solapados pasa por la deduplicación del historial.
- `rejected` indica un lote inválido. Corrige el origen y vuelve a guardarlo, o reinicia con las opciones correctas. `retry` indica un problema de acceso que se reintenta en modo continuo. `pending` indica una descarga cambiante en una pasada única. Con `--log`, activado por el lanzador, se escriben resúmenes sin nombres, rutas, números de serie ni valores clínicos en `watch.log` junto a la base, con dos copias rotativas.

[Contrato de vigilancia](../specs/002-watch-exports/contracts/watch.md) · [Pruebas](../specs/002-watch-exports/quickstart.md)

## Importar el historial manualmente

Descarga el informe desde **Cronología diaria → Exportar CSV**. Para importar un ZIP directamente usa `watch --once --tz Europe/Madrid`. Con `import-csv`,
extrae primero los CSV. Elige uno de estos comandos según la estructura del informe
y sustituye las rutas por las tuyas.

```powershell
uv run --locked tandem-mcp import-csv "C:\Informes\cronologia.csv" --tz Europe/Madrid
```

```powershell
uv run --locked tandem-mcp import-csv "C:\Informes\CGM.csv" "C:\Informes\Basal-doses.csv" "C:\Informes\Bolus.csv" "C:\Informes\Hourly-basal-delivery.csv" --tz Europe/Madrid
```

- El lote entero se confirma o se rechaza. La salida muestra la hora de importación,
  los registros nuevos, repetidos y las filas excluidas por tipo. Un CSV horario puede
  generar 24 registros. Se excluyen las filas capilares identificadas. Omite el archivo
  independiente BG de glucemia capilar.
- Si hay varias bombas, añade `--series "SERIE_ELEGIDA"` con el valor exacto de
  `Serial Number`, incluidos los ceros iniciales. PowerShell puede guardar el comando
  en su historial. Una base admite una sola serie. Sin columna de serie, usa siempre la
  misma etiqueta con `--series` o reserva una base independiente para ese origen.
  El programa no puede distinguir bombas si el archivo omite esa información.
- Usa la zona de las horas exportadas. Un desfase explícito prevalece. Si una hora
  es ambigua o inexistente, el lote requiere información fiable para resolverla.
  Los intervalos horarios también necesitan dos extremos válidos.
- En Windows la base predeterminada es `%USERPROFILE%\AppData\Local\TandemMCP\history.sqlite3`.
  Para cambiarla, usa `--db "D:\Datos\historial.sqlite3"` en importación y servidor.
  El archivo SQLite contiene datos de salud sin cifrado propio. Protégelo junto con
  los CSV y sus copias. Las series y claves se guardan como huellas locales. Los eventos
  solo contienen campos seleccionados. Las respuestas pueden llegar al proveedor de IA
  que elijas.

## Zona horaria y actualizaciones

- Haz una copia local de la base con el vigilante y el cliente cerrados. En bases de versiones anteriores usa el mismo `--tz` que al importar el historial. La beta no puede deducirlo de las fechas UTC ni corregir duplicados anteriores.
- La primera importación aceptada que use una hora sin desfase guarda la zona IANA en esa misma transacción. Si otro lote necesita una zona distinta, se rechaza completo. Las horas con desfase explícito siguen siendo válidas. Las horas ambiguas o inexistentes necesitan resolverse en origen.
- Si el informe contiene horas locales de otra zona, usa una base independiente con `--db` o una exportación con desfases fiables. El lanzador de Windows usa exclusivamente `Europe/Madrid`.
- Elige una base por bomba. El vigilante comprueba la serie seleccionada incluso si ya ha visto el ZIP. En un CSV mixto, las filas de otras bombas se cuentan como `other_series` sin interpretar su contenido. La estructura de cada archivo debe seguir siendo válida.

## Consultar un intervalo

Ejemplo de `get_therapy_timeline` para la [muestra sintética](../tests/fixtures/tandem-synthetic.csv) en hora de Madrid

```json
{"start":"2026-12-11T20:00:00+01:00","end":"2026-12-11T23:00:00+01:00","types":["glucose","basal","bolus"],"limit":250}
```

| Herramienta | Resultado |
| --- | --- |
| `get_source_status` | Recuentos y fechas globales por tipo, última importación y extremos de MCG. |
| `get_latest_glucose` | Última medición almacenada y hora de la última importación aceptada. |
| `get_glucose_history` | Solo MCG, en orden temporal y con unidad de origen. |
| `get_therapy_timeline` | Eventos en orden temporal. Sin filtros incluye también los carbohidratos. |

Los intervalos incluyen el inicio y excluyen el final, hasta 30 días de tiempo transcurrido.
Los resultados usan UTC. Las basales con intervalo que se solapen se devuelven completas.
Usa entre 1 y 1000 registros por página. Repite los argumentos con `cursor` igual a
`next_cursor` hasta que sea nulo. Si entran eventos nuevos, reinicia el recorrido.

`imported` indica que se ha importado una fuente que declara ese tipo. Una página vacía
puede corresponder a un hueco. `not_imported` indica que falta importar ese tipo.
`unsupported` señala tipos sin lector confirmado. Ningún hueco demuestra que no se
administrara insulina. Las fechas extremas tampoco garantizan cobertura continua.

## Formatos comprobados

Se aceptan las cabeceras españolas verificadas y las variantes en inglés de la tabla, UTF-8 con o sin BOM, coma o punto y coma,
decimales con punto o coma y fechas ISO o día/mes/año con hora. Las fechas horarias
agregadas requieren AAAA-MM-DD. La detección no depende del nombre del fichero.

| Perfil | Datos interpretados |
| --- | --- |
| MCG de [CGMPy](https://github.com/javierpa95/cgmpy/blob/main/cgmpy/data/specialized.py) | `Timestamp` y `CGM Glucose Value (mg/dL)`. |
| MCG separado de [aidR](https://www.stat.ethz.ch/CRAN/web/packages/aidR/vignettes/format-tandem-source.html) | `Event Date Time`, descripción EGV y `Readings` con mg/dL o mmol/L. |
| Basal separada | `Commanded Basal Dose (units of insulin)` conserva U solicitadas. No se deduce una tasa del tiempo hasta la fila siguiente. |
| Basal horaria | Serie, `Event Date` y 24 columnas de 00 a 23 o de 12 AM a 11 PM. U administradas en el intervalo original. No sumar estos totales a las dosis individuales. |
| [Bolo separado de 20 columnas](../tests/fixtures/bolus.csv) | Hora de finalización, tipo, método, estado, componentes de comida y corrección e información de la parte extendida. `Carb Size` positivo genera un evento asociado en gramos. Su hora identifica el hito del bolo, sin inferir la ingesta. |
| [Conjunto experimental](../tests/fixtures/tandem-synthetic.csv) | Una fila por evento con `Type`, ID opcional, MCG, basal en U o U/h, bolos con horas y cantidades solicitada y administrada independientes. La estructura es sintética. |

Los límites explícitos LO/LOW, HI/HIGH y comparadores < o > se conservan como
estado, con el umbral separado si existe. No se interpretan códigos numéricos especiales.
Una cantidad desconocida queda en `null`. Un cero registrado se conserva. El bolo
extendido conserva su componente separado sin sumarlo de nuevo al total.
Los nombres, notas y columnas ajenas se omiten. Categorías de bolo desconocidas,
unidades incompatibles y filas de tipo no reconocido requieren revisar el formato.

Para MCG la identidad es serie e instante. Para insulina se usa `Event ID` si existe.
En su ausencia se usa hora y clase de basal o hito, hora, tipo y método de bolo.
Una colisión de claves sin ID dentro del mismo archivo se rechaza. Entre informes,
la misma clave exige contenido idéntico. Si los informes cambian la forma de identificar
el mismo evento, no se puede garantizar la correspondencia. Mantén el mismo perfil.
Las lecturas antiguas nuevas se incorporan aunque existan otras posteriores.

### Perfil verificado en España

El ZIP contiene cinco CSV con BOM UTF-8, coma y
horas locales ISO sin desfase. Se contrastaron los registros del informe con la base
temporal. Las pruebas del repositorio utilizan solo filas sintéticas.

- MCG exige la descripción EGV en mg/dL. Se rechazan descripciones de sensor sin confirmar. Glucosa contiene registros de otro tipo con notas que se excluyen del historial MCG.
- Dosis basales aporta U prescritas por evento. Suministro basal por hora identifica las U suministradas en cada intervalo de 0 a 23. Los dos tipos cuentan como registros basales. No sumes las dos fuentes.
- Bolo aporta la hora de finalización y la insulina suministrada. La solicitada y el inicio general quedan en `null`. La parte extendida tiene sus propias fechas y estado. Se conservan las categorías originales en español. El tipo «Anular» y el estado de finalización son campos distintos. Los carbohidratos positivos originan eventos asociados al bolo.
- La compatibilidad comprobada se limita a estas cabeceras y categorías. Un cambio de formato o de unidad requiere otra validación.

Consulta la [guía de análisis](analysis.es.md) para el diario, los cambios de equipo, la glucemia capilar confirmada y los ajustes de bolos.

## PDF de Tandem Source

Guarda en la carpeta vigilada el ZIP y el informe PDF original combinado en español (mg/dL, resumen general, cronograma diario y configuración). Admite también un PDF solo de configuración con la serie. Usa la zona local de la exportación. Tras actualizar, ejecuta `uv sync --locked` y reinicia el cliente MCP y el vigilante. En Windows abre `Iniciar-TandemMCP.cmd` y mantén la ventana abierta. Cada archivo se confirma por separado. Los PDF contienen datos privados y los nombres de perfil se comparten con el cliente.

- Consulta `get_pump_settings_history` incluyendo el día de configuración. `settings`, `pump_config` y `pdf_summary` se sitúan a medianoche local por convención. Es la fecha de observación. El perfil marcado como activo corresponde a la subida. Las tablas de promedios del informe no suman dosis. Para acceder a todos los tramos usa la cronología con `types=["settings"]`.
- En `get_therapy_timeline` pide `sleep`, `exercise`, `suspension`, `profile_change`, `maintenance`, `manual_stop` o `alert`. Se han comprobado imágenes de 2432 píxeles de ancho con el diseño español. Las fechas se deducen del orden de las gráficas. Los iconos pueden superponerse o pasar inadvertidos. El horario estimado se corta a medianoche. Las franjas de modo se redondean a cinco minutos. Se omiten los días con cambio de hora. Un marcador de mantenimiento puede corresponder al cartucho o al sitio. La alerta de MCG fuera de alcance requiere hora impresa y coincidencia gráfica única. Los cambios de perfil carecen de nombre histórico confirmado.
- En `get_glucose_metrics` y `compare_periods` usa `options.pump_mode` con `sleep`, `exercise` o `suspension`. Añade `mode_after_hours` para el periodo posterior al final observado o `ref_pump_mode` para comparar modos. Las lagunas no confirman inactividad. Comprueba los eventos con el gráfico original.
- Los conflictos rechazan el lote por defecto. Con `watch --isolate-hourly` una discrepancia de total basal horario ya guardado se conserva como `basal_conflict` aparte, con ambos valores. El cálculo sigue usando el anterior y los análisis del periodo incluyen un aviso. No se corrige automáticamente ninguna dosis.
No se infieren de otras mediciones. Consulta la [guía de validación](../specs/002-watch-exports/quickstart.md).
