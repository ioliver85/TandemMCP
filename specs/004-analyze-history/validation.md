# Validación de la beta acumulativa 0.7.0-beta.1

13 de diciembre de 2026 · Windows · CPython 3.12.15 · Solo datos sintéticos.

| Historia | Evidencia |
| --- | --- |
| US1 | tests/test_analysis.py verifica umbrales inclusivos, 4.032 muestras en menos de 20 KB, hasta 366 días, cobertura, comparación por hora, unidades y día de 23 horas. |
| US2 | Secuencias separadas por huecos, cambios directos de bajo a alto, contexto, ventanas nocturnas y noches parciales. |
| US3 | Bolo con hidratos y dos correcciones automáticas, campos históricos recuperables sin duplicación, comparación por perfil y tramo. Se rechazan agregados solapados. |
| US4 | Importación de diario, etiquetas de comidas, cambios de equipo, capilares confirmadas, identidad de serie, rechazo atómico y deduplicación. |
| US5 | Tres fechas con bajadas sobre cuatro, distinción de antecedentes con seguimiento incompleto y denominadores de bolos con cobertura. |
| US6 | Informe bilingüe estructurado, HTML de solo creación, demo de 28 días, selecciones de curvas y PDF A4 de dos páginas revisado con Poppler. |

- `uv run --locked --offline coverage run -m pytest -q`, `coverage combine` y `coverage report` dieron 100 pruebas superadas y 96 % de cobertura total. Ruff pasó en src, tests y examples.
- Cliente oficial en memoria y stdio en inglés y español. Las 22 herramientas se descubren e invocan. Se comprobó el recurso ui://tandem/review.html y las opciones de consulta por stdio.
- Compilación offline de wheel y sdist e instalación del wheel con dependencias ya disponibles en el entorno. Ejecución de examples/check_client.py, examples/render_demo.py --check y examples/analysis_demo.py.
- Chrome sin interfaz. Dos gráficas, 252 puntos iniciales, selección de curva individual, ancho de 340 px sin desbordamiento de página. Simulación local de ui/initialize y ui/notifications/tool-result en un iframe. Sin prueba de un anfitrión comercial de MCP Apps.

## Límites

No hay validación clínica. No se usaron datos personales. Quedan por contrastar las columnas adicionales con exportaciones españolas reales, el formato de texto nativo de los ajustes y otros sistemas operativos. Las observaciones de perfil son transcripciones. El archivo de glucemia requiere confirmación del operador. La salida PDF utiliza la impresión del navegador. Se excluyeron las integraciones 0.8. No se publicaron versiones.
