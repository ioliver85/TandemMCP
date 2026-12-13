<!-- Sync Impact Report
De 1.0.0 a 1.1.0. El alcance y la fidelidad de los datos incluyen el historial
de insulina registrado por la bomba. Los demás principios siguen vigentes.
-->
# Constitución de TandemMCP

## Principios

### I. Acceso conforme al origen

Los datos deben proceder de exportaciones que aporta la persona autorizada
o de una integración aprobada para la cuenta y región de destino.

### II. Consultas de solo lectura

Las herramientas del agente consultan el historial. La importación la
controla el operador. El servidor carece de controles de bomba y funciones de dosificación.

### III. Fidelidad de los datos

Cada registro conserva su unidad, hora del evento y procedencia. Los datos
de insulina mantienen el significado de origen, como cantidad solicitada,
cantidad administrada o tasa programada. Las horas ambiguas y los conflictos
requieren una resolución explícita.

### IV. Privacidad de los datos

El servidor limita las respuestas a los datos necesarios para la consulta.
Los registros, las pruebas y el repositorio usan datos sintéticos o contienen
únicamente metadatos técnicos sin identificar al titular.

### V. Validación reproducible

Cada entrega comprueba el flujo a través de un cliente MCP. La documentación
identifica la muestra usada y las variantes de datos que cubre cada prueba.

## Alcance

TandemMCP ofrece consultas retrospectivas de glucosa e insulina para un
historial personal. La fecha de la última importación y la de la última
medición o evento se comunican por separado.

## Flujo de trabajo

La especificación define escenarios observables. El plan describe el contrato
y los controles de integridad. La validación documenta los formatos y
configuraciones comprobados antes de declarar compatibilidad.

## Gobernanza

Cada cambio en el origen, los datos expuestos o el contrato MCP se revisa
contra estos principios. Las enmiendas se documentan y se versionan
semánticamente según el impacto que tengan en las reglas existentes.

**Versión** 1.1.0 | **Adopción** 2026-12-12 | **Última enmienda** 2026-12-12
