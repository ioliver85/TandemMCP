# Validación local en Windows · 13 de diciembre de 2026

- 110 pruebas superadas y cobertura del 95 % con coverage, pytest y las dependencias bloqueadas.
- La prueba de Tk usa un formulario oculto y una base temporal. Cubre alta y cierre de días, franja nocturna, asociación y edición de comida, cancelación y eliminación.
- Un cliente MCP conectado por stdio ve el alta, cambio y borrado en la base temporal. Se verifican el solapamiento, los controles de edición concurrente, los cambios de hora y el recuento único.
- Ruff y la comprobación de la demostración reproducible han pasado. El acceso local abrió la ventana con el historial predeterminado sin guardar anotaciones reales.
- La ejecución de la interfaz bajo Xvfb en Linux queda para CI.
