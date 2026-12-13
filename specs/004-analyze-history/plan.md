# Implementation Plan — Análisis local
## Summary
Seis incrementos trazables a [spec.md](spec.md). Un solo paquete con contrato aditivo.
## Technical Context
Python 3.12, SQLite, zoneinfo, Pydantic, MCP stdio, pytest y HTML autónomo. Sin servicios ni dependencias nuevas. Validación con el SDK en memoria y por stdio. Una transacción de lectura por consulta, series ordenadas con búsqueda binaria y resultados de ejemplo acotados.
## Constitution Check
Antes y después del diseño se mantienen origen local autorizado (I), importación y escritura de informes solo por CLI (II), marcas UTC y distinción entre solicitado y suministrado (III), etiquetas acotadas sin notas y ejemplos sintéticos (IV), cliente real y formatos documentados (V). No se relajan las reglas de conflictos de dosis.
## Project Structure
### Documentation
research.md, data-model.md, contracts/analysis.md, quickstart.md y tasks.md en esta carpeta.
### Source Code
src/tandem_mcp con análisis común, episodios, terapia, contexto, patrones, informes y registro de herramientas. Pruebas en tests y ejemplo reproducible en examples. CLI y servidor comparten cálculos.
## Complexity Tracking
Las ventanas de análisis duran hasta 366 días por periodo. Los registros crudos mantienen su paginación. Se limita la muestra de detalles y se incluyen totales. No se asigna al equipo una duración más allá de los tres primeros días.
