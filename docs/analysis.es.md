# Análisis del historial personal

[Inicio](../README.es.md) · [English](analysis.md) · [Especificación](../specs/004-analyze-history/spec.md)

## Probar la beta

Actualiza el entorno con `uv sync --locked` y reinicia el cliente MCP. Con la misma configuración de 0.1 aparecerán las cuatro consultas originales y 18 nuevas. Para probar el informe sin acceder a tu base ejecuta `uv run --locked python examples/analysis_demo.py` y abre `build/demo.html`. La demo reemplaza ese archivo con un ejemplo sintético de 28 días.

Prueba estas preguntas eligiendo fechas con historial importado.

- «Compara las cuatro últimas semanas disponibles con las cuatro anteriores en Madrid. Dime la cobertura de cada periodo y las horas que más contribuyeron al cambio en el tiempo en rango».
- «Revisa las noches de 22 a 7. Distingue las recortadas. De cada bajada dame la cronología de tres horas antes y una después».
- «Busca entre las 20 y las 23 los bolos con 40–55 g. Separa los casos con otros bolos durante las cuatro horas siguientes».
- «Prepara un informe para consulta. Muestra los datos ausentes y las fechas que sustentan cada patrón».

## Contrato de lectura

Las herramientas analíticas reciben `start` incluido y `end` excluido, ambos con desfase. Cada periodo admite hasta 366 días transcurridos. La cronología y el historial crudo conservan 30 días y paginación. Las fechas de respuesta son UTC. Las agrupaciones usan `options.tz` (Europe/Madrid por defecto). Elige la zona de análisis expresamente si es otra. Los extremos del historial y la última importación son globales.

Ejemplo de `compare_periods` para comparar lunes a viernes con sábado y domingo del mismo mes. Los días de la semana no presuponen asistencia al colegio.

```json
{
  "start": "2026-01-01T00:00+01:00",
  "end": "2026-02-01T00:00+01:00",
  "options": {
    "tz": "Europe/Madrid", "low": 70, "high": 180,
    "weekdays": [1,2,3,4,5], "ref_weekdays": [6,7],
    "ref_start": "2026-01-01T00:00+01:00", "ref_end": "2026-02-01T00:00+01:00"
  }
}
```

El objeto `options` es opcional. `limit` (1–100, 20 por defecto) acota el detalle. Acorta el periodo para inspeccionar otros ejemplos. Los filtros de días usan 1 lunes a 7 domingo. Las horas enteras `from_hour` y `to_hour` permiten cruzar medianoche. Usa `tag` para filtrar por el diario y `ref_tag` para otro grupo. Sin fechas de referencia se usa el intervalo anterior de igual duración. El esquema publicado por cada herramienta muestra sus filtros.

| Herramienta | Interpretación |
| --- | --- |
| get_glucose_metrics | Media, desviación poblacional, CV, GMI clásico y porcentajes bajo, dentro y sobre el rango. Percentiles horarios 5, 25, 50, 75 y 95. |
| compare_periods | Actual menos referencia. `delta_tir_pp` compara la misma hora. `contribution_pp` divide sus muestras en rango por el total numérico de cada periodo y resta ambas proporciones en puntos. |
| compare_before_after_change | Divide en `change_at` o en el punto medio. Las diferencias no demuestran causalidad. |
| find_glucose_episodes | `kind` low, high o both. `min_minutes` filtra duración. `prior_hours` controla el contexto previo dentro de la consulta. Devuelve los cinco últimos bolos e intervalos previos y sus recuentos. |
| analyze_overnight | `night_start` 22, `night_end` 7. Asigna la noche al día de inicio. `clipped` señala límites recortados por la consulta. Compara noches con y sin lecturas bajas observadas. |
| get_episode_context | Hasta 24 h de lecturas, bolos, anotaciones y agregados basales completos. Selecciona la ventana alrededor del episodio. |
| analyze_meals / compare_meals | Bolos con hidratos entre `grams_min` y `grams_max`. `meal_tag` y `ref_meal_tag` asocian etiquetas del diario por instante exacto del bolo. |
| get_post_bolus_response | Incluye bolos sin hidratos. `bolus_at` filtra un instante. |
| analyze_control_iq | Registros de bolos automáticos, porcentaje de unidades de bolo, secuencias consecutivas separadas hasta `sequence_minutes` (120) y basal horaria suministrada. |
| get_pump_settings_history / compare_pump_settings | Separa campos observados en un bolo de los perfiles transcritos. Compara campos presentes en dos observaciones consecutivas del mismo perfil y tramo. La fecha es de observación. |
| get_diary | Anotaciones por etiqueta opcional. |
| compare_capillary | Capilar menos MCG numérica más próxima, con ambas horas. `tolerance_minutes` de 0 a 15, por defecto 5. Empates a favor de la anterior. |
| analyze_site_changes | Tres tramos de 24 horas desde cada cambio anotado dentro de la consulta, hasta el siguiente cambio o el fin del periodo. |
| find_similar_situations | Una coincidencia por día. Criterios explícitos o `reference_at` del propio intervalo. Hasta diez curvas y medianas posteriores. |
| detect_recurring_patterns | Detecta franjas con lecturas altas, bajas, automatismos o valores altos tras bolo con hidratos. `min_days` 3 y `min_coverage_pct` 70 por defecto. Incluye días comparables, fechas, variabilidad por día de semana y comparación con el fin de semana. |
| prepare_clinical_review | Compara periodos, resume meses, noches, bolos, cambios y patrones. Selecciona hasta cinco episodios por duración y propone preguntas para consulta. |

### Cómo interpretar las cifras

- El rango inclusivo predeterminado 70–180 mg/dL es configurable. Las lecturas en mmol/L se multiplican por 18 para el análisis. Se conservan las originales. TIR, TBR y TAR se estiman por fracción de muestras numéricas, sin interpolar. La cobertura mide intervalos de cinco minutos con lectura numérica desde el inicio. No equivale al tiempo de uso certificado del sensor. LO, HI y límites no numéricos quedan excluidos y contabilizados.
- Se usa [GMI clásico de 2018](https://pubmed.ncbi.nlm.nih.gov/30224348/) con 3,31 + 0,02392 × media en mg/dL. Se omite con menos de 14 días completos, cobertura inferior al 70 % o franjas que excluyen parte del periodo. [Consenso sobre métricas](https://pmc.ncbi.nlm.nih.gov/articles/PMC6973648/).
- Cada episodio es una secuencia observada fuera de rango. Un hueco superior a 7,5 minutos o una lectura sin valor numérico la interrumpe. La duración va de primera a última muestra, cero para una sola. Las marcas de velocidad `rapid_rate` (3 mg/dL/min) y duración `prolonged_minutes` (30) son filtros descriptivos configurables. Una curva no confirma una falsa alarma.
- El bolo español usa la hora de finalización. Se busca la última lectura desde diez minutos antes hasta el bolo, el máximo observado durante cuatro horas y valores horarios cercanos (±5 minutos dentro del tramo). Revisa cobertura, ventanas recortadas, datos ausentes y bolos solapados. No se conoce la hora real de ingesta.
- El suministro basal se suma solo en intervalos íntegros administrados en U. Los totales son registros disponibles. Evita interpretar ausencia de registros como cero. Los bolos con cantidad desconocida impiden dar un total del grupo. No se reconstruyen suspensiones, modos de la bomba ni insulina activa.
- En antecedentes, `hour` elige hora local y `glucose_min/max`, `carbs_min/max`, `bolus_min/max`, `automatic_min`, `sd_max` y `trend` acotan los casos. Se usan las últimas `prior_hours` (3) dentro del periodo. La tendencia rising/falling/stable usa una diferencia de más de ±5 mg/dL en unos 15 minutos. Con referencia se excluye su fecha, se usa por defecto la misma hora y tendencia disponible, y se prioriza la glucosa más próxima a ±20 mg/dL (`glucose_tolerance`). Sin referencia se toma el primer caso del día. Se cuentan resultados a `follow_hours` (1–6, por defecto 6) con al menos un 70 % de intervalos y lectura en los últimos cinco minutos. Se informa de casos incompletos. Son antecedentes, no predicciones.
- Para patrones horarios el denominador cuenta fechas con cobertura de sensor suficiente en esa hora. Para valores altos tras bolos cuenta fechas con bolos con hidratos y cobertura suficiente en las tres horas posteriores. Los automatismos dependen de la disponibilidad de los bolos. Una correlación temporal no identifica una causa.

## Diario de acontecimientos

En Windows abre [Diario-TandemMCP.cmd](../Diario-TandemMCP.cmd) después de instalar e importar el historial. El formulario utiliza la base local predeterminada y la hora de Madrid. La serie se obtiene del historial.

- **Día completo**. Para «hoy está enfermo», elige `enfermo` y deja la misma fecha al inicio y al final. Del 13 al 16 se incluyen los cuatro días. Si aún no sabes cuándo acabará, marca **Sigue en curso**. En **Historial** selecciona la anotación y pulsa **Finalizar periodo…** para indicar el último día.
- **Franja horaria**. Para `futbol` elige 17:30 y 19:00 o escribe las horas exactas. La franja incluye el inicio y excluye el final. Si termina de madrugada, cambia la fecha de fin.
- **Momento puntual** registra una hora concreta. **Comida con bolo** permite elegir un bolo importado con hidratos y etiquetarlo, por ejemplo, como `macarrones`. Si cambias la fecha, pulsa **Cargar bolos**. Usa `meal_tag` para consultar esa comida.

En **Comida con bolo**, si dejas la etiqueta en blanco el formulario usa `comida`.
Puedes escribir **Primer plato**, **Segundo plato**, **Postre** y **Observaciones**
con espacios y acentos. Cada campo es opcional y admite hasta 500 caracteres.
En **Historial**, busca cualquier fragmento y abre la anotación para ver el detalle.
Los clientes MCP pueden leer estos textos. Evita nombres y datos identificativos.

En el chat, `add_diary_event` y `update_diary_event` aceptan `first_course`,
`second_course`, `dessert` y `notes` para `meal`. Omitir conserva el campo y
una cadena vacía lo borra. Reinicia los clientes abiertos tras actualizar.
En `analyze_meals`, `get_post_bolus_response` y `compare_meals`, usa
`food` para buscar un fragmento en los tres platos, sin distinguir mayúsculas.
En `compare_meals` usa `ref_food` para otro alimento en la referencia.
Por ejemplo, compara «arroz» y «pasta» indicando el mismo periodo para ambos.
Las observaciones quedan fuera de ese filtro. El texto describe lo anotado y la
hora corresponde al bolo. Una coincidencia de texto no confirma la ingesta.

Revisa y confirma la anotación. En **Historial** puedes buscar, editar o eliminar entradas. Las anotaciones pueden coincidir. Cada lectura cuenta una vez en la unión de franjas de una etiqueta. La ausencia de una etiqueta solo indica que no consta en el diario.

### Diario desde el chat

Conecta un cliente de confianza con `serve --allow-diary-writes` y la base de siempre. Mantén el resto de argumentos. Quita esa opción y reinicia la conexión para desactivar las cuatro operaciones. El cliente es responsable de solicitar la confirmación humana. Consulta [Seguridad y privacidad](../SECURITY.md#seguridad-y-privacidad).

| Petición de ejemplo | Operación |
|---|---|
| «Apunta que tiene fiebre desde ayer y sigue en curso» | `add_diary_event` con `tag=fiebre`, `mode=day`, fecha inicial y `open_ended=true`. |
| «Registra fútbol de 17:30 a 19:00» | `add_diary_event` con `mode=interval` y ambas fechas y horas. |
| «Anota macarrones con el bolo de la comida» | Consulta la cronología y usa `mode=meal` con la marca exacta de un único bolo con hidratos. Si hay dudas, aclara qué bolo corresponde. |
| «Corrige el inicio del partido a las 17:15» | `update_diary_event` con el nuevo inicio. Para cambiar el modo indica también el inicio. |
| «Ayer fue el último día con fiebre» | `close_diary_event` con la última fecha incluida. |
| «Borra la anotación duplicada» | `delete_diary_event` devuelve primero una vista previa. Tras confirmación expresa repite con el mismo `event_id` y el `confirmation_token` recibido en esa sesión. Caduca en cinco minutos. |

Usa `get_diary` para recuperar el `event_id` vigente, también en otro hilo. Si la entrada cambió, vuelve a leerla. Las altas idénticas devuelven `duplicate`. Para `day` sin fin ni `open_ended` se guarda un día. Escribe fechas AAAA-MM-DD e instantes ISO con desfase o en hora de Madrid. Las horas ambiguas requieren desfase. En las respuestas el final en UTC es exclusivo.

### Consultas por etiqueta

- En `get_glucose_metrics` usa `{"tag":"futbol","tag_scope":"during"}` para el tiempo anotado. Es el filtro predeterminado. Para puntos conserva el día local entero. Con `day` seleccionas los días completos que toca la actividad. Con `after` seleccionas las seis horas desde el final de cada franja cerrada o desde cada punto. Puedes cambiar `after_hours` entre 1 y 48. Amplía la consulta para cubrir las horas posteriores.
- En `compare_periods` usa `{"tag":"enfermo","ref_tag_scope":"outside"}` y añade `ref_start` y `ref_end` iguales al inicio y al fin de la consulta para comparar con el resto del mismo periodo. En `analyze_control_iq` consulta `daily` con `tag` para ver bolos y basales registrados por fecha.
- En `analyze_overnight` usa `{"tag":"futbol","min_duration_minutes":61}` para las noches que empiezan en días con alguna sesión cerrada de al menos 61 minutos. Añade `"exclude_tag":true` para el otro grupo.
- `get_diary` y la cronología con tipo `diary` devuelven también periodos iniciados antes de la consulta que se solapen con ella. El resultado usa `end_at` exclusivo en UTC o `open_ended` para los que siguen en curso.

## Importar contexto sin dar permisos de escritura al agente

Guarda uno o varios CSV UTF-8 fuera del repositorio y de la carpeta vigilada. Para el CSV usa la serie exacta de la bomba. La base sigue admitiendo una sola serie. Las etiquetas y códigos de perfil son visibles en el cliente, usa seudónimos sin datos privados.

Para días completos usa `--tz Europe/Madrid` y escribe como final el último día incluido. Deja `end_at` vacío y escribe `true` en `open_ended` para un periodo abierto. Sin `mode` se conserva el formato puntual anterior.

```csv
series,at,kind,tag,mode,end_at,open_ended
DEMO,2026-12-13,diary,enfermo,day,2026-12-16,
DEMO,2026-12-13T17:30,diary,futbol,interval,2026-12-13T19:00,
DEMO,2026-12-17,diary,resfriado,day,,true
```

Ejemplo de anotaciones puntuales y otros registros

```csv
series,at,kind,tag,value
DEMO,2026-01-20T17:00+01:00,diary,futbol,
DEMO,2026-01-20T20:00+01:00,diary,pizza,
DEMO,2026-01-20T22:00+01:00,capillary,,110
DEMO,2026-01-21T07:00+01:00,site_change,,
```

Transcribe los ajustes del informe de la bomba en otro CSV. Usa tramos HH:MM, basal en U/h, ratio en g/U, objetivo en mg/dL y factor en mg/dL por U. Estos ejemplos son ficticios.

```csv
series,at,kind,profile,segment,basal_rate,carb_ratio,target_mg_dl,correction_factor
DEMO,2026-01-20T12:00+01:00,settings,A,07:00,0.5,15,110,50
DEMO,2026-01-30T12:00+01:00,settings,A,07:00,0.5,14,110,50
```

```powershell
uv run --locked tandem-mcp import-context "D:\Informes\diario.csv" --tz Europe/Madrid
uv run --locked tandem-mcp import-context "D:\Informes\ajustes.csv" --tz Europe/Madrid
```

No se admite el texto libre pegado desde Tandem. Los nombres, notas y columnas no previstas se rechazan. El diario admite etiquetas de 1–32 letras minúsculas ASCII, dígitos, guiones y guiones bajos. Las consultas de cronología pueden solicitar explícitamente `diary`, `site_change`, `capillary`, `settings` o `bolus_settings`.

Para **recuperar campos de bolos antiguos**, extrae el CSV de bolos y vuelve a importarlo con `import-csv` y la zona original. El vigilante sigue omitiendo los ZIP idénticos. Solo si has confirmado que el archivo Glucosa contiene mediciones capilares, usa `import-csv Glucosa.csv --tz Europe/Madrid --confirm-capillary`. El vigilante las sigue excluyendo. Estas variantes nuevas se han probado con datos ficticios.

## Informe local

```powershell
uv run --locked tandem-mcp report "D:\Informes\consulta.html" --start 2026-01-01T00:00+01:00 --end 2026-02-01T00:00+01:00 --tz Europe/Madrid
```

Elige una carpeta existente y un archivo nuevo. Abre el HTML sin conexión y usa **Imprimir / PDF → Guardar como PDF**. Los clientes con MCP Apps pueden mostrar las curvas en el chat. Otros reciben datos estructurados. Tanto el HTML como el PDF contienen datos de salud sin cifrar. El HTML incluye también el detalle estructurado de la consulta. Revisa las opciones de privacidad de tu cliente antes de usar información real.
