# Modelo de datos

## Lectura MCG

| Campo | Descripción |
| --- | --- |
| `measured_at` | Instante de la medición, normalizado a UTC. |
| `value` | Valor numérico en la unidad de origen. Es nulo si el formato confirmado señala un límite sin valor numérico. |
| `unit` | `mg/dL` o `mmol/L`. Debe constar en la exportación o en el formato documentado que se haya validado. |
| `status` | `numeric`, `above_sensor_range` o `below_sensor_range`. Los estados deben corresponder al significado documentado en el formato. |
| `source` | `tandem_source_csv` en la primera versión. |
| `series_id` | Identificador local interno de la serie seleccionada. No se devuelve por MCP. |

El importador acepta horas con desfase explícito. Para horas locales sin desfase requiere
la zona IANA indicada por el operador. Si esa zona produce dos instantes posibles o ninguno,
el lote requiere una fuente que permita resolver el instante y se rechaza mientras sea ambiguo.
El agente recibe la hora de la medición, preservando los huecos del origen.

La pareja serie e instante identifica una lectura. Si coinciden también valor, unidad y
estado, la fila cuenta como repetida. Una diferencia abre un conflicto y revierte el lote.
Se admiten lecturas anteriores a la última disponible. Cada almacén de la primera versión
mantiene una serie, seleccionada por el operador cuando el archivo incluye varias bombas.

## Registro de basal

Incluye `occurred_at`, `end_at` si la fuente define un intervalo, y las cantidades o tasas
disponibles. Cada medida indica `value`, `unit` (`U` o `U/h`) y `meaning`
(`scheduled`, `commanded`, `delivered` o `unspecified`). El registro indica si es
un evento o un agregado. Una dosis solicitada por la bomba conserva esa semántica y una
tasa programada de perfil conserva la suya. Un agregado horario mantiene el intervalo
que declara su fuente, aunque cruce un límite de la consulta.

## Bolo

Incluye `occurred_at` con `time_kind` para indicar si la hora identifica inicio,
finalización u otro hito del origen. Si el CSV los diferencia, se conservan
`started_at` y `completed_at`. Incluye `requested_units`, `delivered_units`,
`bolus_type`, `delivery_method` y `completion_status` cuando estén disponibles.
Los campos desconocidos se representan como nulos. Los tipos y estados solo se
normalizan si el formato confirmado documenta su equivalencia.

## Identidad de los eventos de insulina

La hora por sí sola puede coincidir para eventos distintos. Las variantes confirmadas
usan el identificador de origen cuando exista o una clave compuesta cuya identidad
pueda validarse para ese formato. Si la identidad es ambigua entre informes solapados,
el importador informa del problema en lugar de fusionar los eventos. Las claves de
la base y los números de serie permanecen locales.

## Importación

Cada importación aceptada registra la hora UTC de finalización y el número de filas nuevas,
repetidas y excluidas por tipo. La inserción y su registro se confirman
en una transacción. Los errores describen el problema y la posición de la fila, cuando proceda.
Se omiten nombres, rutas privadas, números de serie, valores de glucosa y cantidades
de insulina en registros técnicos.

## Estado del origen

Se deriva de los registros y de las importaciones aceptadas. Incluye por tipo el recuento,
las fechas extremas y si se ha importado algún archivo que declare ese tipo. Las fechas
extremas describen la extensión del historial, que puede contener huecos.

## Criterios de la primera implementación

Clave de insulina por tipo e ID de origen, si consta. Sin ID se usa el instante y
la clase de basal o, para el bolo, el hito, tipo y método. Dos filas sin ID con la
misma clave dentro de un archivo son ambiguas. Entre informes, la misma clave
exige contenido idéntico. Los carbohidratos de un bolo se identifican por ese bolo,
con la hora del hito de referencia, sin inferir la hora de la ingesta. Los gramos
también forman parte de la comprobación de conflicto del bolo. El formato horario
aporta U administradas en un intervalo local completo. Nunca sumar automáticamente
los agregados a las dosis individuales. Cada base corresponde a una única serie.
