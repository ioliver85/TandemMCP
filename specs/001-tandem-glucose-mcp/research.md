# Investigación de TandemMCP

## Exportación oficial

**Decisión.** Importar el CSV que el operador descarga desde Cronología diaria.

**Motivo.** La guía personal española documenta la exportación y un máximo de 30 días
por informe. También indica que una exportación puede contener varias bombas. Tandem señala
que los datos de la bomba llegan a Source con retraso. La fecha de exportación e importación
es independiente de la fecha de la medición. [Guía personal de Tandem Source](https://assets.ctfassets.net/k5s5iz8jouwn/2DxqKVWWoh1d1NoLP46ICi/575929f26a8823f1b3cfdd60c4abc9e2/user-guide-tandem-source-personal-es-intl-aw1020567.pdf#page=14), [sincronización de Tandem Source](https://www.tandemdiabetes.com/support-center/software-and-apps/tandem-source/article/data-sharing-capability-tandem-source).

**Alternativas.** El acceso automatizado al portal y la API interna se ven afectados por las
restricciones de los términos publicados para España. No se encontró una API pública de Tandem
para una cuenta personal. Glooko documenta una vinculación con Tandem Source, pero ofrece su
API directa a cuentas comerciales elegibles. Su disponibilidad para el usuario concreto queda
por verificar. [Términos de Tandem, sección 3](https://www.tandemdiabetes.com/es-ES/legal/terms-of-use),
[vinculación con Glooko](https://support.glooko.com/hc/en-gb/articles/51486040659603-How-to-Connect-Your-Tandem-Source-Account-to-Glooko),
[API directa de Glooko](https://developers.glooko.com/docs/directintegrations).

## Referencias de código

- **CGMPy, MIT.** Su clase `TandemDiabetes` mapea dos columnas de fecha y glucosa del sensor.
  Su fixture permite contrastar los resultados esperados con una muestra sintética. Se propone
  adaptar el mapeo de columnas para nuestro importador, conservando el aviso MIT si se incorpora
  código o fixtures. [Clase TandemDiabetes](https://github.com/javierpa95/cgmpy/blob/main/cgmpy/data/specialized.py#L177-L212),
  [fixture sintético](https://github.com/javierpa95/cgmpy/blob/main/tests/fixtures/devices/tandem_constant_120.csv).
- **aidR, GPL-3.0.** El lector de Tandem Source identifica un formato distinto con ficheros por tipo,
  fechas locales y cabeceras que dependen del idioma. Documenta por separado dosis basal
  ordenada, totales por hora y bolos con insulina administrada y estado. La documentación
  orienta una implementación independiente que conserve el significado de cada campo.
  [Lector de aidR](https://github.com/madleina/aidR/blob/main/R/01g_tandem_source.R),
  [ejemplo de exportación](https://www.stat.ethz.ch/CRAN/web/packages/aidR/vignettes/format-tandem-source.html).
- **tconnectsync v3.0.3, MIT.** Sus pruebas de G6 y G7 muestran por qué conviene separar
  la fecha de la medición de la de incorporación a la bomba, especialmente con lecturas
  recuperadas a posteriori. También aporta casos para lecturas con estado especial. La versión
  documenta una corrección tras un cambio en el backend de Source. Se toma como referencia para
  diseñar pruebas sintéticas. [Procesador MCG](https://github.com/jwoglom/tconnectsync/blob/v3.0.3/tconnectsync/sync/tandemsource/process_cgm_reading.py),
  [pruebas MCG](https://github.com/jwoglom/tconnectsync/blob/v3.0.3/tests/sync/tandemsource/test_process_cgm_reading.py),
  [versión 3.0.3](https://github.com/jwoglom/tconnectsync/releases/tag/v3.0.3).
- **SDK oficial de MCP para Python, MIT.** Adopta la biblioteca del protocolo y el ejemplo
  de servidor con resultados estructurados y transporte `stdio`.
  [Código y documentación](https://github.com/modelcontextprotocol/python-sdk).

## Datos de la bomba

La guía personal de Tandem documenta basales, bolos, carbohidratos, suspensiones,
actividades de sueño y ejercicio, cambios de equipo y alarmas en la vista Cronología diaria.
También sitúa los perfiles personales en el informe Ajustes de la bomba. La disponibilidad
de un evento en pantalla no confirma que aparezca como columna o fila en el CSV de cada
cuenta. Las referencias públicas permiten preparar pruebas para basales y bolos sin
presuponer los campos de la exportación española. [Guía personal de Tandem Source](https://assets.ctfassets.net/k5s5iz8jouwn/2DxqKVWWoh1d1NoLP46ICi/575929f26a8823f1b3cfdd60c4abc9e2/user-guide-tandem-source-personal-es-intl-aw1020567.pdf#page=12),
[ejemplo de aidR](https://www.stat.ethz.ch/CRAN/web/packages/aidR/vignettes/format-tandem-source.html).

## Validación de formato en España

La [comprobación posterior del ZIP español](../002-watch-exports/quickstart.md)
confirmó cinco CSV. La [guía de importación](../../docs/import.es.md) detalla las
cabeceras admitidas, la distinción entre dosis y agregados, y los datos excluidos.
Para cada variante nueva hay que volver a comprobar unidades, horas y categorías.
