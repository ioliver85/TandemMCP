"""Translate human-readable diagnostics only. Never copy input values into errors."""

import re

ENGLISH = {
    "Agregados basales solapados.": "Overlapping basal aggregates.",
    "Se requiere un archivo HTML nuevo.": "A new HTML file is required.",
    "Contexto local inválido.": "Invalid local context.",
    "Cantidad no válida.": "Invalid amount.",
    "Cantidad no finita.": "Amount must be finite.",
    "Lectura MCG vacía.": "Missing CGM reading.",
    "Límite MCG inválido.": "Invalid CGM limit.",
    "Categoría o estado no reconocido.": "Unknown category or status.",
    "Intervalo basal inválido.": "Invalid basal interval.",
    "Falta cantidad o tasa basal.": "Missing basal amount or rate.",
    "Agregado sin intervalo.": "Missing aggregate interval.",
    "Fecha de agregado inválida.": "Invalid aggregate date.",
    "Fecha fuera de rango.": "Date out of range.",
    "Fin de bolo anterior al inicio.": "Bolus ends before it starts.",
    "Bolo sin hora.": "Missing bolus time.",
    "Cabecera española incompleta o desconocida.": "Incomplete or unknown Spanish header.",
    "Cabecera horaria no admitida.": "Unsupported hourly header.",
    "Unidad no admitida.": "Unsupported unit.",
    "Varias columnas MCG.": "Multiple CGM columns.",
    "Falta descripción para distinguir MCG de glucemia capilar.": "A description is required to distinguish CGM and capillary glucose.",
    "Falta cabecera de fecha.": "Missing date column.",
    "Cabecera o unidad no admitida.": "Unsupported header or unit.",
    "Descripción de glucemia no reconocida.": "Unknown blood glucose description.",
    "Descripción MCG no admitida. Se requiere EGV.": "Unsupported CGM description. Expected EGV.",
    "Tipo de evento no admitido.": "Unsupported event type.",
    "Zona IANA desconocida.": "Unknown IANA time zone.",
    "Serie vacía.": "Empty pump serial number.",
    "Cabecera duplicada o vacía.": "Duplicate or empty header.",
    "Número de columnas incorrecto.": "Wrong column count.",
    "Falta la serie de la bomba.": "Missing pump serial number.",
    "Hay varias bombas. Seleccione una serie con --series.": "Multiple pumps found. Select one with --series.",
    "Identidad ambigua de evento sin ID en el mismo archivo.": "Ambiguous event without an ID in the same file.",
    "No se pudo leer el CSV UTF-8.": "Could not read the UTF-8 CSV.",
    "Sin registros importables para la serie elegida.": "No importable records for the selected pump.",
    "Formato de fecha no admitido.": "Unsupported date format.",
    "Falta zona horaria o desfase explícito.": "Missing time zone or explicit UTC offset.",
    "Hora local inexistente.": "Nonexistent local time.",
    "Hora local ambigua. Se necesita el desfase.": "Ambiguous local time. Supply the offset.",
    "Hora o fecha inválida.": "Invalid date or time.",
    "La base pertenece a otra serie.": "This database belongs to another pump.",
    "La zona horaria no coincide con la del historial. Revise --tz.": "Time zone differs from the stored history. Check --tz.",
    "Conflicto de contenido para el mismo registro.": "Conflicting contents for the same record.",
    "Filtro de tipos inválido.": "Invalid type filter.",
    "Límite fuera de 1 a 1000.": "Limit must be between 1 and 1000.",
    "El intervalo debe ser positivo y de hasta 30 días.": "The interval must be positive and at most 30 days.",
    "Cursor inválido.": "Invalid cursor.",
    "Cursor inválido o caducado. Reinicie la consulta.": "Invalid or expired cursor. Restart the query.",
    "ZIP demasiado grande o con demasiadas entradas.": "ZIP is too large or contains too many entries.",
    "ZIP con ruta, enlace, cifrado o anidamiento no admitido.": "ZIP contains an unsafe path, link, encrypted entry or nested archive.",
    "Método de compresión no admitido.": "Unsupported compression method.",
    "ZIP dañado, incompleto o incompatible.": "Damaged, incomplete or incompatible ZIP.",
    "ZIP sin CSV de terapia o MCG.": "No therapy or CGM CSV in the ZIP.",
    "La descarga supera 32 MiB.": "Download exceeds 32 MiB.",
    "Carpeta no disponible.": "Folder unavailable.",
    "Archivo o base de datos no disponible.": "File or database unavailable.",
    "Los tiempos deben estar entre 1 y 86400 segundos.": "Times must be between 1 and 86400 seconds.",
    "No se encuentra la carpeta de exportaciones.": "Export folder not found.",
    "La base y el registro deben ser archivos distintos.": "Database and log must be separate files.",
    "Descarga aún en curso. Repetir la pasada.": "Download in progress. Run the scan again.",
    "Error de acceso a la carpeta o al almacén local.": "Could not access the folder or local database.",
    "No se pudo consultar la base local.": "Could not query the local database.",
    "Argumentos de consulta inválidos.": "Invalid query arguments.",
}


def message(text: str, lang: str) -> str:
    if lang == "es":
        return text
    location = re.fullmatch(r"Archivo (\d+), fila (\d+)\. (.*)", text)
    prefix = ""
    if location:
        file, row, text = location.groups()
        prefix = f"File {file}, row {row}. "
    return prefix + ENGLISH.get(text, "Operation failed.")
