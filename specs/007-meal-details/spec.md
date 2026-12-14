# Detalle de comidas

Como persona que lleva el diario quiero guardar primer plato, segundo plato,
postre y observaciones en la misma anotación, encontrar un alimento y comparar
la evolución tras los bolos asociados. La hora registrada sigue siendo la del bolo.

## Plan y contrato

- Conservar la identidad por etiqueta e instante y añadir al JSON del diario
  los campos opcionales `first_course`, `second_course`, `dessert` y `notes`.
  Cada uno admite 500 caracteres Unicode. Sin migración ni cambios en terapia.
- Formulario y MCP comparten validación. Al editar, omitir conserva y el texto
  vacío borra ese campo. Impedir convertir una comida con detalles sin retirarlos.
  Las escrituras MCP siguen requiriendo habilitación explícita.
- Buscar en el diario por texto. En análisis, `food` y `ref_food` seleccionan
  platos por fragmento sin distinguir mayúsculas. No inferir ingesta por una nota.

## Aceptación

Probar con CSV sintéticos y bases temporales en el formulario y por MCP.
Verificar alta, edición parcial, límites, consulta, duplicados, búsqueda,
comparación, compatibilidad con entradas antiguas y rechazo fuera de comida.
Comprobar el modo de lectura, la integridad de terapia, Ruff y pytest.
