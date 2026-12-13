# Tareas de TandemMCP

## Fase 1. Preparación
- [X] T001 Fijar Python 3.12, uv y SDK 2.x en pyproject.toml y uv.lock y proteger datos en .gitignore (FR-006).

## Fase 2. Base común
- [X] T002 [P] Probar horas locales y validar instantes con zona IANA o desfase en tests/test_dates.py y src/tandem_mcp/dates.py (FR-010).
- [X] T003 [P] Crear el esquema transaccional por serie y apertura de solo lectura en src/tandem_mcp/store.py (FR-001, FR-005, FR-006).

## Fase 3. US1 P1. Historial MCG
Validar que el recorrido paginado recupera solo el sensor, incluso con huecos.
- [X] T004 [P] [US1] Probar MCG y exclusión capilar en tests/test_source_csv.py (SC-003).
- [X] T005 [P] [US1] Probar con cliente real el historial, límites y paginación en tests/test_mcp_stdio.py (SC-001).
- [X] T006 [US1] Leer CSV con serie seleccionable en src/tandem_mcp/source_csv.py y exponer import-csv en src/tandem_mcp/cli.py. Conservar mg/dL o mmol/L y numeric, above_sensor_range o below_sensor_range (FR-001, FR-002, FR-005).
- [X] T007 [US1] Implementar get_glucose_history en src/tandem_mcp/server.py y páginas en src/tandem_mcp/store.py con 1 a 1000 filas, 250 por defecto y hasta 30 días (FR-003, FR-010).

## Fase 4. US2 P1. Cronología
Comparar un tramo con varios eventos a la vez y un agregado solapado.
- [X] T008 [P] [US2] Crear tests/fixtures/tandem-synthetic.csv y probar formatos separados en tests/test_source_csv.py (SC-005).
- [X] T009 [P] [US2] Verificar filtros, orden, solapamiento y campos nulos en tests/test_mcp_stdio.py (SC-001).
- [X] T010 [US2] Importar basales en U o U/h con scheduled, commanded, delivered o unspecified y bolos con campos ausentes nulos y carbohidratos explícitos en src/tandem_mcp/source_csv.py (FR-007, FR-008, FR-009).
- [X] T011 [US2] Añadir get_therapy_timeline a src/tandem_mcp/server.py con estados por tipo (FR-007, FR-009).

## Fase 5. US3 P2. Última medición y disponibilidad
Comparar una base ausente y una con mediciones históricas.
- [X] T012 [P] [US3] Probar ambos estados por stdio en tests/test_mcp_stdio.py (SC-004).
- [X] T013 [US3] Exponer get_latest_glucose y get_source_status en src/tandem_mcp/server.py con fechas y recuentos en src/tandem_mcp/store.py (FR-003, FR-009).

## Fase 6. US4 P3. Actualizaciones
Repetir, completar huecos y rechazar un conflicto preservando el lote anterior.
- [X] T014 [P] [US4] Probar lotes y conflictos en tests/test_store.py y caducidad en tests/test_mcp_stdio.py (SC-002).
- [X] T015 [US4] Validar identidad, atomicidad y revisión del cursor en src/tandem_mcp/store.py y src/tandem_mcp/source_csv.py (FR-004, FR-010).

## Fase 7. Validación y entrega
- [X] T016 Verificar privacidad, instalación y cliente real en tests/test_mcp_stdio.py y documentar configuración, variantes y límites en README.md y specs/001-tandem-glucose-mcp/quickstart.md (FR-005, SC-001 a SC-005).

## Dependencias y estrategia
T001 precede a T002 y T003. El primer incremento es US1. US2 y US3 aprovechan
la lectura común de US1. US4 verifica la actualización de todas las anteriores.
Cerrar con T016. En paralelo se pueden preparar T004 y T005, T008 y T009,
T012 con la revisión de formatos y las dos suites de T014 entre sí.
Ejecutar pruebas antes de implementar cada historia y repetirlas tras integrarla.
