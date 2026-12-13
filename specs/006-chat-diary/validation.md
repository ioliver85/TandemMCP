# Validación en Windows · 13 de diciembre de 2026

- 116 pruebas locales superadas con cobertura del 95 %. La cobertura de diary_mcp.py alcanza el 96 %. Ruff y la comprobación de la demostración reproducible pasaron.
- En bases temporales se probó el ciclo de escritura con un cliente stdio, el acceso desde otra sesión, la configuración de solo lectura y los errores sin eco de argumentos. Se conservaron los registros originales y la última fecha de importación.
- Se comprobó que una confirmación caducada o destinada a otra versión falla incluso si se borra y se recrea una anotación idéntica. La tabla diary_revisions se crea al cambiar el diario. Contiene únicamente identificadores internos y contadores.
- El listado por stdio con la configuración local devolvió 22 herramientas de consulta y 4 del diario. Esta comprobación solo solicitó el catálogo de herramientas. No se escribieron anotaciones reales ni se reiniciaron sesiones de Codex existentes.
