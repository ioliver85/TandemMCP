# 002 · Importación local de descargas

El operador descarga de Tandem Source. Un proceso independiente observa una carpeta local y mantiene el historial personal que ya consulta el agente.

## Historias y aceptación

- US1 (P1). Como operador quiero guardar un CSV en la carpeta y consultarlo por MCP después de finalizar la descarga. Un cambio de tamaño o fecha reinicia la espera. Copiar el mismo contenido con otro nombre, incluso tras reiniciar, no cambia la fecha de importación.
- US2 (P1). Quiero guardar un ZIP sin descomprimirlo. Sus CSV forman un único lote. Si falla cualquiera de los incluidos, el historial y la fecha de última importación se conservan.
- US3 (P2). Quiero detectar fallos y detener o reiniciar el proceso. Un informe inválido no impide cargar el siguiente. El resumen no revela datos personales.

## Requisitos

- FR-001. Observar solo archivos regulares .csv y .zip de la carpeta indicada, incluidos los presentes al inicio, sin modificar originales ni seguir enlaces. Esperar estabilidad y omitir descargas parciales.
- FR-002. Usar la misma SQLite, zona IANA, selección de serie, validaciones y deduplicación de 001. Registrar la huella de cada descarga aceptada de manera atómica.
- FR-003. Leer los CSV del ZIP en memoria con límites de tamaño y número de entradas. Excluir el archivo capilar BG y rechazar lotes incompatibles, dañados o inseguros.
- FR-004. Permitir ejecución continua o una pasada, distinguir duplicados, fallos de formato y fallos transitorios de acceso. Los fallos de acceso se reintentan. Conservar errores sin filas originales, rutas, nombres ni números de serie.
- FR-005. La descarga sigue siendo manual. El servidor MCP mantiene únicamente sus cuatro herramientas de lectura. Sin conexión al portal ni acceso a credenciales.

## Criterios de éxito

SC-001. La primera descarga genera una sola importación persistente y una consulta MCP real ve el resultado.
SC-002. Ningún lote rechazado deja eventos o huellas de éxito. Un archivo corregido se procesa sin reiniciar.
SC-003. Las pruebas de 001 y las pruebas de carpeta pasan con datos sintéticos.

## US4 (P1) · Exportación de España

FR-006. Importar el ZIP con cabeceras españolas y fechas locales. Distinguir las lecturas EGV del archivo Glucosa, conservar las dosis basales prescritas y los agregados horarios suministrados por separado y preservar los estados y las partes extendidas de los bolos.
SC-004. Un ZIP sintético de cinco CSV produce los recuentos esperados, sin incluir glucemia capilar ni deducir cantidades solicitadas. Verificar localmente la correspondencia con el informe del operador antes de cargar el historial personal.
