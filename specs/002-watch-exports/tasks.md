# Tareas 002

## Preparación
- [X] T001 Verificar flujo de operador y límites de privacidad en specs/002-watch-exports/contracts/watch.md y pyproject.toml (FR-005).

## Base
- [X] T002 Probar atomicidad y copias repetidas en tests/test_watch.py (FR-002, SC-001).
- [X] T003 Añadir la huella transaccional en src/tandem_mcp/store.py y entrada desde memoria en src/tandem_mcp/source_csv.py (FR-002).

## US1 P1 · CSV estable
Comprobar que solo se acepta una copia estable aun tras reiniciar.
- [X] T004 [P] [US1] Probar descargas parciales y cambios en tests/test_watch.py (FR-001).
- [X] T005 [US1] Desarrollar el sondeo y la captura estable en src/tandem_mcp/watch.py (FR-001, FR-002).

## US2 P1 · ZIP
Verificar un ZIP válido y otro con conflicto sin cambios parciales.
- [X] T006 [P] [US2] Probar ZIP anidados, límites y lotes en tests/test_watch.py (SC-002).
- [X] T007 [US2] Validar archivos y leer lotes comprimidos en src/tandem_mcp/watch.py (FR-003).

## US3 P2 · Ejecución y diagnóstico
Confirmar recuperación, salida limpia y consulta real de datos nuevos.
- [X] T008 [P] [US3] Probar ejecución de la CLI junto al cliente en tests/test_mcp_stdio.py (SC-001, FR-005).
- [X] T009 [US3] Incorporar watch y opciones de ejecución a src/tandem_mcp/cli.py y src/tandem_mcp/watch.py (FR-004).

## Entrega
- [X] T010 Verificar tests/ y documentar resultados y operación en README.md y specs/002-watch-exports/quickstart.md (SC-003).

## Dependencias
Tras la base común, entregar CSV, añadir ZIP y cerrar con CLI y validación. T004 y T006 se pueden preparar en paralelo con T008 en un archivo de pruebas distinto. Los cambios de tests/test_watch.py se integran en secuencia.

## US4 P1 · España
Tras T010, verificar un lote de cinco CSV y contrastarlo en local con el informe de origen.
- [X] T011 [US4] Reproducir la estructura española con filas sintéticas en tests/test_spanish.py (SC-004).
- [X] T012 [US4] Reconocer cabeceras, unidades y categorías y excluir Glucosa en src/tandem_mcp/source_csv.py (FR-006).
- [X] T013 [US4] Verificar los resultados por MCP, la segunda carga y los límites documentados en README.md y specs/002-watch-exports/quickstart.md (SC-004).
