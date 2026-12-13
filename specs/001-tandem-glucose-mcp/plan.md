# Plan de implementación de TandemMCP

**Fecha** 2026-12-12

**Estado** Implementado y verificado con pruebas sintéticas y una comprobación local del formato español

**Especificación** [TandemMCP](spec.md)

## Resumen

El operador exporta la Cronología diaria de Tandem Source e importa el CSV en Windows.
TandemMCP guarda lecturas MCG, basales y bolos en SQLite. El cliente de IA inicia el servidor
local por `stdio` y consulta las series individuales o la cronología conjunta.
La obtención directa de la plataforma queda para una fase con acceso aprobado.

## Contexto técnico

- Python 3.12 como versión de referencia para Windows, con dependencias fijadas por `uv`.
- SDK oficial de MCP para Python 2.x y un cliente MCP real para verificar el contrato.
- Biblioteca estándar para CSV y SQLite. `zoneinfo` junto con `tzdata` para zonas IANA en Windows.
- Una base local por historial personal, con un archivo bajo el perfil del usuario. El servidor
  de consultas abre la base en modo de solo lectura y arranca sin abrir un puerto de red.
- Consultas paginadas con ventanas de hasta 30 días. Cada herramienta devuelve datos estructurados.
- La [variante española](../002-watch-exports/quickstart.md) contiene cinco CSV. Las pruebas del repositorio usan únicamente datos sintéticos.

## Comprobación de la constitución

| Principio | Aplicación |
| --- | --- |
| Acceso conforme al origen | Descarga oficial a cargo del operador. |
| Consultas de solo lectura | Importador local independiente del servidor MCP. |
| Fidelidad | Hora y unidad verificadas, deduplicación por tipo y reporte de conflictos. Los datos de insulina conservan el significado de origen. |
| Privacidad | Sin credenciales de Tandem. Las respuestas omiten nombres y números de serie. El cliente o proveedor del modelo puede recibir las lecturas que el usuario le permite consultar. |
| Validación | Pruebas sintéticas de importación y contrato, seguidas de una comparación con la exportación de referencia. |

El contrato, el modelo y la guía de validación concretan estos controles. Los resultados
de ejecución figuran en la guía de validación.

## Estructura

```text
src/tandem_mcp/
  dates.py            # Fechas y validación de cambios horarios
  cli.py              # Importación local y arranque del servidor
  source_csv.py       # Identificación y normalización de glucosa, basales y bolos
  store.py            # Importaciones atómicas y consultas SQLite
  server.py           # Herramientas MCP
examples/check_client.py  # Verificación de CLI y cliente stdio
tests/
  fixtures/           # Solo datos sintéticos
  test_dates.py
  test_source_csv.py
  test_store.py
  test_mcp_stdio.py
```

## Hitos

1. **Formato e importación.** Preparar una muestra sintética basada en las referencias.
   Contrastar las cabeceras de cada variante con la exportación correspondiente. Fijar fechas, idioma, unidades y selección de bomba. Si el formato genera
   ficheros separados, aceptar la importación local de cada CSV confirmado. Implementar la
   importación transaccional y comprobar solapamientos, conflictos y cambios horarios.
2. **Servidor MCP.** Exponer las herramientas del contrato, incluida la cronología por tipo,
   y comprobarlas mediante un cliente real con la base de pruebas.
3. **Validación para el usuario.** Verificar un intervalo contra el CSV exportado y confirmar
   que el cliente muestra los tiempos de los eventos, las unidades y la procedencia. Comparar
   una basal y un bolo con el informe, usando la representación y el estado que registre la fuente.
4. **Sincronización directa, en otra especificación.** Verificar un mecanismo aprobado para
   la región y el tipo de cuenta. Un adaptador podría escribir en el mismo almacén sin
   modificar las herramientas que usa el agente.

## Diseño y validación

- [Investigación y referencias de código](research.md)
- [Modelo de datos](data-model.md)
- [Contrato de herramientas MCP](contracts/mcp-tools.md)
- [Guía de validación](quickstart.md)


## Decisiones de implementación

Cargar uno o varios CSV en una sola transacción. Separar cabeceras explícitas de MCG,
basal, agregado horario y bolo con carbohidratos del perfil conjunto sintético.
Validar cada variante por sus campos, sin adivinar por posición. Rechazar ambigüedades.
Guardar contenido normalizado y claves internas, usar una instantánea SQLite por consulta
y cursores ligados a revisión, filtro, tamaño y ventana. Declarar los tipos aún sin
soporte. Publicar comandos y pruebas reproducibles en README.md.
