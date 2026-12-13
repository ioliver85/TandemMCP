# Datos
Reutilizar events, identidad por tipo y marca temporal, más tramo y perfil para ajustes, más etiqueta para diario. La serie se contrasta con la base y jamás se proyecta. El operador incluye serie en el fichero de contexto. Campos numéricos de contexto del bolo opcionales. Base anterior sin esos campos legible. Nuevas observaciones separadas para preservar deduplicación del bolo.

El sensor se normaliza a mg/dL para análisis. Original conservado. Observaciones LO/HI sin sustitución numérica. Desconocido y cero son diferentes. Ventanas [inicio, fin) en UTC, días y horas en zona IANA. Comparaciones expresadas como actual menos referencia. Episodio e informe son derivados, no se persisten en SQLite.
