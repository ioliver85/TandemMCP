# Plan 002 · Importación automática local

Python 3.12 y biblioteca estándar. Ampliar el CLI del operador con watch. Usar sondeo por metadatos y reloj monotónico, copia estable en memoria y lectura de ZIP con zipfile sin extracción a disco. El importador admite fuentes de bytes además de rutas. Un CSV independiente constituye un lote. Para varios CSV relacionados usar un ZIP. Guardar en SQLite una huella SHA-256 de la descarga dentro de la transacción de eventos. La inserción única previene carreras entre dos vigilantes. No cambiar las importaciones explícitas de 001.

Archivos en src/tandem_mcp. CLI en cli.py, normalización en source_csv.py, huellas en store.py y vigilancia en watch.py. Verificar con pytest, Ruff y cliente MCP real. Detallar límites y uso en README.md.

La constitución 1.1.0 conserva los cinco principios. Solo se consumen exportaciones del operador. La vigilancia es independiente de MCP, conserva el significado de las medidas y evita registrar datos de salud o nombres de archivos. Pruebas exclusivamente sintéticas.

Para US4, validar los perfiles españoles por cabecera completa en src/tandem_mcp/source_csv.py antes de normalizar las columnas al modelo común. Las categorías de bolo se conservan en el idioma de la exportación y se limitan a un vocabulario explícito. Probar con filas inventadas y verificar la carga del operador fuera del repositorio.
