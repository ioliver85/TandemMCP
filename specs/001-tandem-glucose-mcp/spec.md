# Especificación de TandemMCP

**Creada** 2026-12-12

**Estado** Implementación probada con datos sintéticos y [perfil español verificado](../002-watch-exports/quickstart.md)

**Objetivo** Consultar desde un agente de IA la glucosa del sensor, las basales y los
bolos registrados en Tandem Source.

## Escenarios de usuario y pruebas

### Historia 1. Consultar el historial de glucosa (P1)

Como titular o persona autorizada, quiero consultar desde el agente la glucosa del sensor
en un intervalo para revisar las lecturas que figuran en Tandem Source.

**Prueba independiente.** Importar una exportación de Cronología diaria y consultar un intervalo
que incluya lecturas del sensor y otras clases de eventos.

1. Dada una exportación admitida, al consultar el intervalo el agente recibe únicamente lecturas
   MCG, con su fecha de medición, unidad y procedencia.
2. Si el intervalo supera el tamaño de una respuesta, el agente puede pedir la página siguiente
   hasta recuperar todas las lecturas en orden.
3. Si el intervalo carece de lecturas, la respuesta devuelve una colección vacía y muestra
   las fechas extremas de los datos disponibles, si los hay.

### Historia 2. Consultar la cronología de glucosa e insulina (P1)

Como titular o persona autorizada, quiero consultar basales y bolos en el mismo intervalo
que la glucosa del sensor para revisar qué quedó registrado en la bomba.

**Prueba independiente.** Importar una muestra con lecturas MCG, basales y bolos, incluidos
dos eventos de insulina con la misma hora y un evento con campos incompletos.

1. Al consultar el intervalo, el agente recibe las lecturas y los eventos de insulina en
   orden temporal y puede filtrar el resultado por tipo.
2. Para una basal, se indica si el origen registra una cantidad en unidades, una tasa en
   unidades por hora o ambas. Cuando conste, se identifica cuál es programada, solicitada
   o administrada.
3. Para un bolo, la cantidad administrada y la solicitada se identifican por separado
   cuando existan. Se conserva el tipo y el estado del bolo si el origen los especifica.
4. La respuesta conserva eventos distintos con la misma hora. Indica si para un tipo
   solicitado aún no hay datos importados o si la consulta devuelve cero registros del intervalo.

### Historia 3. Consultar la lectura más reciente (P2)

Como usuario, quiero saber cuál es la última medición disponible y cuándo se importó el último
lote aceptado para interpretar la antigüedad de los datos.

**Prueba independiente.** Importar un informe histórico y pedir la última lectura y el estado del origen.

1. Aunque la importación sea reciente, la última medición conserva la hora que figura en la exportación.
2. Si aún no hay datos, el agente puede identificar ese estado y dirigir al usuario al flujo de importación.

### Historia 4. Actualizar con exportaciones sucesivas (P3)

Como usuario, quiero aportar nuevos informes que se solapen con los anteriores para conservar
un historial coherente de glucosa e insulina.

**Prueba independiente.** Importar dos informes con lecturas repetidas y, después, un informe
con una lectura en conflicto.

1. Las lecturas idénticas se registran una sola vez. Las lecturas nuevas se incorporan aunque
   su fecha sea anterior a la última medición disponible.
2. Si el informe presenta un conflicto de valor o unidad para el mismo registro, la importación
   indica el motivo y el historial sigue disponible con los datos anteriores.

### Casos límite

- Hora local sin desfase durante el cambio de hora, hora inexistente o zona desconocida.
- Columna o unidad sin reconocer, archivo sin lecturas, y lectura sin valor numérico o con indicador
  inequívoco de límite del sensor.
- Exportación con más de una bomba, glucemia capilar intercalada e importación simultánea a
  una consulta paginada.
- Dosis solicitada sin confirmación de administración, basal agregada por hora, bolo extendido
  y disponibilidad desigual de los tipos de datos por formato.

## Requisitos

### Requisitos funcionales

- **FR-001.** El usuario puede importar un CSV que haya descargado de la Cronología diaria de
  Tandem Source. El agente tiene acceso a las consultas de solo lectura.
- **FR-002.** Las lecturas MCG conservan fecha de medición, unidad, procedencia y valor
  o indicador inequívoco de límite si está disponible. Las consultas de glucosa devuelven MCG.
- **FR-003.** El agente puede pedir la última lectura, recorrer un intervalo de hasta 30 días
  y consultar la fecha de la última importación y los extremos del historial.
- **FR-004.** Una importación repetida preserva el número de lecturas. Una importación rechazada
  conserva las lecturas que ya estaban disponibles e identifica la causa.
- **FR-005.** Los informes con varias bombas requieren que el operador seleccione una serie antes
  de incorporarla. Los nombres, números de serie y archivos completos quedan fuera de las respuestas.
- **FR-006.** Las consultas corresponden a un historial personal. La primera entrega funciona con
  archivos locales y deja la sincronización de plataforma para una integración aprobada.
- **FR-007.** El agente puede consultar una cronología conjunta de glucosa, basales y bolos
  por intervalo y filtrar por tipo. La fuente y la unidad viajan con cada registro.
- **FR-008.** Los eventos de insulina conservan el significado de origen, incluidos el
  estado del bolo y la diferencia entre cantidad y tasa cuando aparezcan. Los campos ausentes
  se señalan como desconocidos. Los registros agregados mantienen su intervalo original.

- **FR-009.** Incorporar carbohidratos explícitos en gramos. Identificar suspensiones, Sueño,
  Ejercicio, alertas y cambios de equipo como tipos sin soporte hasta confirmar el formato.
  Distinguir tipo sin soporte, sin importar e importado incluso si su intervalo está vacío.
- **FR-010.** Normalizar instantes a UTC y rechazar un lote con horas locales ambiguas o
  inexistentes. La paginación debe detectar si cambian los registros entre páginas.

### Entidades

- **Lectura MCG.** Hora de medición, valor y unidad o estado de límite, y procedencia.
- **Registro de basal.** Hora o intervalo, cantidad o tasa explícita, significado y procedencia.
- **Bolo.** Hora, cantidades disponibles, tipo, estado y procedencia.
- **Importación.** Operación local con hora de finalización y recuentos de lecturas nuevas,
  repetidas y excluidas.

## Criterios de éxito

- **SC-001.** Una consulta de glucosa recupera todas las lecturas MCG admitidas del intervalo.
  La consulta combinada recupera las basales y los bolos esperados para ese intervalo.
- **SC-002.** Tras importar dos veces la misma muestra, el recuento y los valores son idénticos.
- **SC-003.** Las marcas de tiempo, unidades y valores de la variante validada coinciden con la
  exportación de referencia, tras tener en cuenta el desfase horario.
- **SC-004.** El agente distingue en todos los escenarios de validación una medición histórica,
  un intervalo vacío y un historial aún sin importar.
- **SC-005.** Los importes de insulina, sus unidades y la clase de entrega coinciden con la
  fuente en todas las variantes validadas. Una cantidad ausente permanece ausente.

## Supuestos

- La primera versión va dirigida a un usuario o cuidador autorizado con una cuenta personal.
  La primera variante regional verificada corresponde a España.
- La exportación es manual. Los datos se actualizan con cada importación aportada por el operador.
  El producto se destina a consultas retrospectivas.
- El soporte se limita a las variantes descritas en la [guía de formatos](../../docs/import.es.md).
