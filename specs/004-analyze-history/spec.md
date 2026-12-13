# Feature Specification — Investigación retrospectiva 0.2.0 a 0.7.0

**Feature Branch** `main` · **Created** 2026-12-13 · **Status** Implementada en beta local · [Validación](validation.md)
**Input** Implementar el roadmap acordado excepto 0.8.0.

## User Scenarios & Testing

### US1 · P1 · Comparar periodos (0.2)
Una familia necesita conocer la cobertura antes de comparar semanas. Dadas cuatro muestras 60, 70, 180 y 190, al consultar el rango inclusivo 70–180 obtiene 25 %, 50 % y 25 % por debajo, dentro y por encima. Puede comparar dos años por separado, elegir franjas y días de semana y ver la contribución horaria. Sin muestras se indica ausencia de datos.

### US2 · P1 · Revisar noches (0.3)
Un cuidador busca episodios altos y bajos y abre el contexto de uno para revisar lecturas, bolos y basales. Dadas dos noches que cruzan medianoche, una con un descenso y otra sin él, distingue ambas y puede comparar su contexto. Un hueco interrumpe el episodio.

### US3 · P1 · Revisar la bomba (0.4)
Una persona revisa comidas, intervenciones automáticas y ajustes para una consulta. Ante un bolo con carbohidratos seguido de otro automático, identifica ambos, máxima subida, valores posteriores y solapamientos. Al importar dos configuraciones ve qué campos difieren y puede comparar periodos alrededor del cambio observado.

### US4 · P2 · Incorporar contexto (0.5)
Una familia registra actividades, comidas, cambios de equipo y mediciones independientes. Puede filtrar por etiqueta, comparar glucemia y sensor con sus dos horas, y comparar los días de uso de cada equipo sin cruzar el siguiente cambio.

### US5 · P2 · Buscar antecedentes (0.6)
El usuario busca situaciones con glucosa, hora, tendencia, variabilidad, bolos, hidratos y correcciones similares. Dados tres días con bajadas a la misma hora y otro sin ellas, identifica tres fechas sobre cuatro observadas, abre los ejemplos y distingue seguimientos incompletos.

### US6 · P2 · Preparar consulta (0.7)
El usuario obtiene un informe con comparación anterior, evolución mensual, noches, comidas, automatismos, ajustes, episodios, patrones y preguntas. Puede explorar curvas superpuestas sin conexión e imprimir a PDF. Sin datos se muestran ausencias.

### Edge Cases
Cambio horario, límites del sensor, unidades mixtas, intervalos incompletos, faltantes frente a ceros, reimportación y conflictos, periodos sin historial, final del equipo desconocido y ventanas solapadas.

## Requirements

### Functional Requirements
- FR1 (US1) Calcular media, desviación, CV, GMI, porcentajes y perfil horario con percentiles, cobertura y diferencias para hasta 366 días por periodo.
- FR2 (US2) Devolver horas, extremos, duración observada, velocidades, recuperación y contexto consultable. No diagnosticar lecturas falsas.
- FR3 (US3) Comparar comidas y curvas a 1–4 h, resumir bolos automáticos, secuencias y basal horaria suministrada. Mantener el hito del bolo y los ajustes observados diferenciados de comidas reales y de configuraciones vigentes.
- FR4 (US4) Importar contexto con acción expresa, sin nombres ni notas. Comparar valores cercanos y equipos con fechas verificables.
- FR5 (US5) Mostrar criterios, recuentos, exclusiones, frecuencias, ejemplos fechados y seguimiento hasta seis horas. No predecir ni atribuir causas.
- FR6 (US6) Permitir consultar el resumen en chat, explorar e imprimir localmente y comprobar cada hallazgo por fecha.
- FR7 (todas) Mantener consultas de solo lectura y en dos idiomas, separar medición e importación, preservar las cuatro consultas existentes y proteger identificadores.

### Key Entities
Periodo local, lectura con unidad y procedencia, bolo y componente, intervalo basal, episodio, anotación, configuración observada, comparación e informe.

## Success Criteria

### Measurable Outcomes
- SC1 Resumir 4.032 lecturas en una sola respuesta sin perder los denominadores y reproducir los porcentajes de US1.
- SC2 Superar los seis escenarios con datos ficticios. Cero dobles sumas de basal y cero interpolaciones en huecos.
- SC3 Consultar cada capacidad con un cliente en español e inglés sin exponer nombres, notas, series ni rutas privadas. Generar un informe local sin recursos remotos.

## Assumptions
La familia elige zona y umbrales de análisis. El intervalo esperado entre lecturas es cinco minutos. Las fechas de ajustes son observaciones. Se admite transcripción estructurada cuando no existe una muestra de texto nativo. Quedan fuera integraciones externas, dosificación, control de bomba y alertas en tiempo real.
