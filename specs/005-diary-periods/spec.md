# Diario con duración y mantenimiento local

13 de diciembre de 2026 · Ampliación de US4 y US5 de la especificación 004.

## Historias y aceptación
1. P1. Como cuidador anoto un instante, una franja incluso nocturna, días completos o una comida con su bolo. Del 13 al 16 se incluyen los cuatro días. Puedo dejar un periodo abierto y cerrarlo después. Se admiten varias etiquetas en el mismo momento. No se pide la serie en el formulario.
2. P1. Consulto una lista filtrable, corrijo o elimino una anotación tras confirmar. Se rechazan conflictos, cambios de historial y ediciones obsoletas sin modificar lecturas ni dosis. Cancelar o repetir el alta no cambia datos. Se conservan las entradas antiguas y su precisión.
3. P1. El diario y la cronología muestran acontecimientos solapados aunque empiecen antes del intervalo. Puedo comparar periodos con y sin una etiqueta, analizar el ejercicio y las seis horas posteriores, consultar las noches de los días de ejercicio y comparar la insulina registrada por día de enfermedad. Una muestra cuenta una vez por consulta incluso con franjas solapadas.

## Límites
Las fechas de la interfaz son locales de Madrid. Un día puede durar 23 o 25 horas. Se rechazan horas ambiguas o inexistentes sin desfase. No se inventa el final de una anotación abierta. La ausencia de una etiqueta significa que no consta en el diario. El MCP mantiene el acceso de solo lectura.
