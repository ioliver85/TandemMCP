# Informes españoles de Tandem Source

## Escenarios y plan
Al dejar un PDF combinado y el ZIP en la carpeta vigilada, el operador obtiene
el historial CSV y contexto adicional sin reescribir terapia ni diario. Validar
la serie de la bomba, formato, periodo y zona antes de confirmar por archivo.
Los conflictos revierten el lote. Nunca registrar identificadores ni texto crudo.

1. Extraer perfiles por tramo con precisión de día. Validar cada basal diaria
   por integración. Separar configuración, horarios y resúmenes de los eventos.
2. Leer gráficos de días consecutivos en orden de página. Etiquetar resultados
   como estimaciones, sin asumir el nombre del perfil ni el tipo de recambio.
   Omitir imágenes no reconocidas y señalar los límites de cobertura.
3. Reutilizar la cronología, ajustes, comparación y filtros de métricas por modo.
   Mantener escrituras MCP limitadas al diario con habilitación explícita.

## Validación
Pruebas con muestras sintéticas, SQLite temporal y cliente MCP. Comprobar
límites, importación repetida, separación de orígenes, rechazos, filtros y
ausencia de cambios en registros previos. Ejecutar Ruff y pytest.
