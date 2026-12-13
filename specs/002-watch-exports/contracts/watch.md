# Comando de operador

`tandem-mcp watch [CARPETA] [--db ARCHIVO] [--tz ZONA] [--series SERIE] [--interval SEGUNDOS] [--settle SEGUNDOS] [--once] [--log]`

Carpeta explícita existente, sin recursión. Si se omite, se crea Downloads/TandemMCP en el perfil del usuario. Sondeo cada 5 segundos y 10 segundos de estabilidad por defecto. Una pasada observa, espera y procesa las descargas estables. El modo continuo termina con Ctrl+C. Informes de estado por archivo sin nombres ni datos de salud. La segunda copia exacta de una descarga aceptada no registra otra importación. Los rechazos se revisan de nuevo al cambiar el archivo o reiniciar. Hasta 128 entradas por ZIP y 32 MiB para la descarga y para el total descomprimido. No se admiten ZIP anidados ni cifrados. Contrato MCP 001 sin cambios.


En modo continuo se anuncia watching y después imported, duplicate, retry o rejected por cada resultado. Con --once, un archivo cambiante puede producir pending. Salida 0 para éxito o parada por Ctrl+C, 1 si quedan incidencias en una pasada y 2 para configuración inválida. --log guarda resúmenes con rotación junto a la base. El lanzador Iniciar-TandemMCP.cmd selecciona Europe/Madrid y --log.

En el ZIP español, Glucosa con columna Nota se cuenta entre las filas excluidas. Solo MCG con descripción EGV es glucosa del sensor. Las columnas horarias van de 0 a 23. La finalización del bolo es su hito principal. Las fechas específicas de su parte extendida son independientes del hito principal.
