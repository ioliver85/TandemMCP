# Tasks · Análisis del historial

## 1 Preparación
- [X] T001 Revisar .gitignore, contratos y CLI en src/tandem_mcp/cli.py y preparar pruebas sintéticas en tests/test_analysis.py.

## 2 Base
- [X] T002 Validar periodos y registro MCP en src/tandem_mcp/analysis.py y src/tandem_mcp/server.py.

## 3 · Métricas y periodos · 0.2
- [X] T003 [US1] Probar 4 muestras y comparación horaria en tests/test_analysis.py.
- [X] T004 [US1] Implementar métricas y periodos en src/tandem_mcp/core.py y src/tandem_mcp/analysis.py y exponer el contrato en src/tandem_mcp/server.py.

## 4 · Episodios y noches · 0.3
- [X] T005 [US2] Probar medianoche, huecos y valores extremos en tests/test_analysis.py.
- [X] T006 [US2] Implementar episodios y noches en src/tandem_mcp/episodes.py y exponer el contrato en src/tandem_mcp/server.py.

## 5 · Bomba y comida · 0.4
- [X] T007 [US3] Probar respuesta, administración y cambios observados en tests/test_analysis.py.
- [X] T008 [US3] Implementar bomba y comida en src/tandem_mcp/therapy.py y exponer el contrato en src/tandem_mcp/server.py.

## 6 · Contexto · 0.5
- [X] T009 [US4] Probar importación atómica, pares y equipos en tests/test_analysis.py.
- [X] T010 [US4] Implementar contexto en src/tandem_mcp/context.py y exponer el contrato en src/tandem_mcp/server.py.

## 7 · Antecedentes · 0.6
- [X] T011 [US5] Probar días distintos, criterios y seguimientos incompletos en tests/test_analysis.py.
- [X] T012 [US5] Implementar antecedentes en src/tandem_mcp/patterns.py y exponer el contrato en src/tandem_mcp/server.py.

## 8 · Consulta · 0.7
- [X] T013 [US6] Probar informe, curvas e impresión en tests/test_analysis.py.
- [X] T014 [US6] Implementar consulta en src/tandem_mcp/report.py y src/tandem_mcp/review.html y exponer el contrato en src/tandem_mcp/server.py.

## 9 Validación transversal
- [X] T015 [P] Revisar tests/test_language.py y tests/test_mcp_stdio.py y medir cobertura.
- [X] T016 [P] Actualizar README.md, README.es.md, docs y examples/analysis_demo.py. Comprobar el flujo completo.

## Dependencias y estrategia
T001 → T002 → US1 (mínimo útil) → US2 → US3 → US4 → US5 → US6 → validación. En cada historia pueden prepararse las muestras y el ejemplo de documentación en paralelo. Las modificaciones del registro compartido se integran en secuencia.
