import csv
import io
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .dates import ImportClock, Invalid, timestamp
from .store import save


@dataclass
class Event:
    kind: str
    at: str
    data: dict
    identity: tuple
    location: str = ""


def number(raw):
    if not raw:
        return None
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", raw):
        raise Invalid("Cantidad no válida.")
    value = float(raw.replace(",", "."))
    if not math.isfinite(value):
        raise Invalid("Cantidad no finita.")
    return value


def glucose(row, column, zone):
    at = timestamp(row.get("Timestamp") or row.get("Event Date Time", ""), zone)
    raw = row[column].upper()
    if not raw:
        raise Invalid("Lectura MCG vacía.")
    status = "numeric"
    if raw in ("LOW", "LO", "HIGH", "HI") or raw.startswith(("<", ">")):
        status = (
            "below_sensor_range"
            if raw in ("LOW", "LO") or raw.startswith("<")
            else "above_sensor_range"
        )
        if raw.startswith(("<", ">")) and number(raw[1:].strip()) is None:
            raise Invalid("Límite MCG inválido.")
        value = None
    else:
        value = number(raw)
    data = {"value": value, "unit": column.split("(")[1][:-1], "status": status}
    if raw.startswith(("<", ">")):
        data["limit_value"] = number(raw[1:].strip())
    return Event("glucose", at, data, (at,))


COMMAND = "Commanded Basal Dose (units of insulin)"
MEASURES = {
    COMMAND: ("U", "commanded"),
    "Basal Dose (U)": ("U", None),
    "Basal Rate (U/h)": ("U/h", None),
    "Scheduled Basal Rate (U/h)": ("U/h", "scheduled"),
    "Delivered Basal (U)": ("U", "delivered"),
}
HOURS_24 = [f"{h:02d}" for h in range(24)]
HOURS_12 = [f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}" for h in range(24)]
BOLUS_TYPES = (
    "Food",
    "Meal",
    "Correction",
    "Food / Correction",
    "Food/Correction",
    "Automatic",
    "Automatic Correction",
    "Auto Correction",
    "AutoBolus",
    "Control-IQ",
    "Extended",
    "Standard",
    "Manual",
    "Quick Bolus",
    "Posprandial",
    "Posprandial/corrección",
    "Anular",
    "Automático",
    "Corrección",
)
METHODS = (
    "Automático",
    "Estándar",
    "Extendido",
    "Standard",
    "Extended",
    "Quick",
    "Manual",
    "Automatic",
    "Normal",
    "Dual Wave",
    "Square Wave",
    "Combination",
    "Control-IQ",
)
STATUSES = (
    "Completo",
    "Usuario detenido",
    "Incompleto",
    "Completed",
    "Complete",
    "Canceled",
    "Cancelled",
    "Stopped",
    "Interrupted",
    "Partial",
    "Incomplete",
    "In Progress",
    "Aborted",
    "Not Delivered",
    "Delivered",
    "Pending",
    "Failed",
)


def choice(text, allowed):
    if not text:
        return None
    for label in allowed:
        if label.casefold() == text.casefold():
            return label
    raise Invalid("Categoría o estado no reconocido.")


def identity(row, *fallback):
    return ("id", row["Event ID"]) if row.get("Event ID") else ("composite", *fallback)


def basal(row, zone):
    at = timestamp(row.get("Timestamp") or row.get("Event Date Time", ""), zone)
    end = timestamp(row["End Date Time"], zone) if row.get("End Date Time") else None
    if end and end <= at:
        raise Invalid("Intervalo basal inválido.")
    meaning = choice(
        row.get("Basal Meaning"), ("scheduled", "commanded", "delivered", "unspecified")
    )
    measures = []
    for field, (unit, role) in MEASURES.items():
        value = number(row.get(field))
        if value is not None:
            measures.append(
                {
                    "value": value,
                    "unit": unit,
                    "meaning": role or meaning or "unspecified",
                }
            )
    if not measures:
        raise Invalid("Falta cantidad o tasa basal.")
    kind = choice(row.get("Basal Kind"), ("event", "aggregate")) or "event"
    if kind == "aggregate" and not end:
        raise Invalid("Agregado sin intervalo.")
    data = {"kind": kind, "measures": measures, "end_at": end}
    return Event("basal", at, data, identity(row, at, kind))


def hourly(row, hours, zone):
    try:
        date = datetime.strptime(row["Event Date"], "%Y-%m-%d")
    except ValueError:
        raise Invalid("Fecha de agregado inválida.") from None
    result = []
    for hour, key in enumerate(hours):
        value = number(row[key])
        if value is None:
            continue
        try:
            start = date + timedelta(hours=hour)
            end = start + timedelta(hours=1)
        except OverflowError:
            raise Invalid("Fecha fuera de rango.") from None
        result.append(
            basal(
                {
                    "Timestamp": start.isoformat(),
                    "End Date Time": end.isoformat(),
                    "Delivered Basal (U)": row[key],
                    "Basal Kind": "aggregate",
                },
                zone,
            )
        )
    return result


def bolus(row, zone):
    def instant(field):
        return timestamp(row[field], zone) if row.get(field) else None

    start = instant("Start Date Time")
    completed = instant("Completion Date Time")
    extended_start = instant("Bolex Start Date Time")
    extended_end = instant("Bolex Completion Date Time")
    for left, right in ((start, completed), (extended_start, extended_end)):
        if left and right and right < left:
            raise Invalid("Fin de bolo anterior al inicio.")
    at = start or completed or instant("Timestamp") or instant("Event Date Time")
    if not at:
        raise Invalid("Bolo sin hora.")
    milestone = "start" if start else "completion" if completed else "event"
    subtype = choice(row.get("Bolus Type"), BOLUS_TYPES)
    method = choice(row.get("Bolus Delivery Method"), METHODS)
    grams = number(row.get("Carb Size"))
    data = {
        "time_kind": milestone,
        "started_at": start,
        "completed_at": completed,
        "unit": "U",
        "requested_units": number(row.get("Insulin Requested")),
        "delivered_units": number(row.get("Insulin Delivered")),
        "food_units": number(row.get("Food Delivered")),
        "correction_units": number(row.get("Correction Delivered")),
        "bolus_type": subtype,
        "delivery_method": method,
        "completion_status": choice(row.get("Completion Status Desc"), STATUSES),
        "extended_started_at": extended_start,
        "extended_completed_at": extended_end,
        "extended_units": number(row.get("Bolex Insulin Delivered")),
        "extended_status": choice(row.get("Bolex Completion Status Desc"), STATUSES),
        "standard_percent": number(row.get("Standard Percent")),
        "duration_minutes": number(row.get("Duration (mins)")),
        "carb_grams": grams,
    }
    key = identity(row, at, milestone, subtype, method)
    events = [Event("bolus", at, data, key)]
    settings = {
        name: number(row[label])
        for label, name in (
            ("Target BG (mg/dL)", "target_mg_dl"),
            ("Correction Factor", "correction_factor"),
            ("Carb Ratio", "carb_ratio"),
            ("BG (mg/dL)", "bolus_bg_mg_dl"),
        )
        if row.get(label)
    }
    if settings:
        events.append(
            Event(
                "bolus_settings",
                at,
                {"bolus_type": subtype, "delivery_method": method, **settings},
                key,
            )
        )
    if grams:
        events.append(
            Event(
                "carbs",
                at,
                {"grams": grams, "unit": "g", "time_kind": "bolus_" + milestone},
                key,
            )
        )
    return events


# Only accept the complete Spanish layouts. The two sets of completion
# fields in the 20-column file refer to different parts of the bolus.
ES_DEVICE = {
    "Tipo de dispositivo": "Device Type",
    "Número de serie": "Serial Number",
    "Fecha y hora del caso": "Event Date Time",
}
ES_CGM = {
    **ES_DEVICE,
    "Descripción": "Description",
    "Lecturas (mg/dl)": "Readings (mg/dL)",
}
ES_BG = {
    **ES_DEVICE,
    "Descripción": "Description",
    "Glucosa (mg/dl)": "BG (mg/dL)",
    "Nota": "Note",
}
ES_BASAL = {**ES_DEVICE, "Dosis basal prescrita (unidades de insulina)": COMMAND}
ES_HOURLY = {
    "Número de serie": "Serial Number",
    "Fecha del evento": "Event Date",
    **{str(h): HOURS_24[h] for h in range(24)},
}
ES_BOLUS = {
    "Tipo": "Type",
    "Tipo de bolo": "Bolus Type",
    "Método de suministro del bolo": "Bolus Delivery Method",
    "Glucosa (mg/dl)": "BG (mg/dL)",
    "Número de serie": "Serial Number",
    "Fecha y hora de finalización": "Completion Date Time",
    "Insulina suministrada": "Insulin Delivered",
    "Alimento suministrado": "Food Delivered",
    "Corrección suministrada": "Correction Delivered",
    "Descripción del estado de finalización": "Completion Status Desc",
    "Fecha y hora de inicio del bolo": "Bolex Start Date Time",
    "Fecha y hora de finalización del bolo": "Bolex Completion Date Time",
    "Insulina suministrada en bolo": "Bolex Insulin Delivered",
    "Descripción del estado de finalización del bolo": "Bolex Completion Status Desc",
    "Porcentaje estándar": "Standard Percent",
    "Duración (minutos)": "Duration (mins)",
    "Cantidad de carbohidratos": "Carb Size",
    "Objetivo de glucemia (mg/dl)": "Target BG (mg/dL)",
    "Factor de corrección": "Correction Factor",
    "I:C": "Carb Ratio",
}


def normalize_headers(headers):
    if "Número de serie" in headers:
        for layout in (ES_CGM, ES_BG, ES_BASAL, ES_HOURLY, ES_BOLUS):
            if layout.keys() == set(headers):
                return [layout[h] for h in headers]
        raise Invalid("Cabecera española incompleta o desconocida.")
    return headers


def profile(headers):
    fields = set(headers)
    if fields == set(ES_BG.values()):
        return {"capillary"}, None
    if {"Event Date", "Serial Number"} <= fields:
        for hours in (HOURS_12, HOURS_24):
            if headers == ["Serial Number", "Event Date", *hours]:
                return {"basal"}, hours
        raise Invalid("Cabecera horaria no admitida.")
    columns = [
        c
        for c in headers
        if c
        in {
            f"{name} ({unit})"
            for name in ("CGM Glucose Value", "Readings")
            for unit in ("mg/dL", "mmol/L")
        }
    ]
    if any(
        field.startswith(
            (
                "CGM Glucose Value",
                "Readings (",
                "Basal Rate (",
                "Basal Dose (",
                "Delivered Basal (",
                "Scheduled Basal Rate (",
            )
        )
        and field not in columns
        and field not in MEASURES
        for field in headers
    ):
        raise Invalid("Unidad no admitida.")
    if len(columns) > 1:
        raise Invalid("Varias columnas MCG.")
    kinds = set()
    if columns and {"Timestamp", "Event Date Time"} & fields:
        if columns[0].startswith("Readings") and "Description" not in fields:
            raise Invalid("Falta descripción para distinguir MCG de glucemia capilar.")
        kinds.add("glucose")
    if fields & MEASURES.keys():
        kinds.add("basal")
    if {"Insulin Requested", "Insulin Delivered", "Bolex Insulin Delivered"} & fields:
        kinds.add("bolus")
    if ("basal" in kinds or "bolus" in kinds) and not (
        {"Timestamp", "Event Date Time", "Start Date Time", "Completion Date Time"}
        & fields
    ):
        raise Invalid("Falta cabecera de fecha.")
    if not kinds or (len(kinds) > 1 and "Type" not in fields):
        raise Invalid("Cabecera o unidad no admitida.")
    if "bolus" in kinds and "Carb Size" in fields:
        kinds.add("carbs")
    return kinds, columns[0] if columns else None


def row_type(row, column, kinds):
    if isinstance(column, list):
        return "basal"
    desc = (row.get("Type") or row.get("Description") or "").casefold()
    if kinds == {"capillary"}:
        if desc not in ("glucosa", "bg", "smbg", "blood glucose"):
            raise Invalid("Descripción de glucemia no reconocida.")
        return "capillary"
    if desc in ("bg", "smbg", "blood glucose"):
        return "capillary"
    if not desc and not ("Type" in row or "Description" in row):
        desc = next(iter(kinds - {"carbs"}))
    if desc == "basal" and "basal" in kinds:
        return "basal"
    if desc in ("bolus", "bolo") and "bolus" in kinds:
        return "bolus"
    if desc in ("egv", "cgm", "glucose", "mcg") and "glucose" in kinds:
        return "glucose"
    raise Invalid("Tipo de evento no admitido.")


def parse_row(row, column, zone, kind):
    if isinstance(column, list):
        return hourly(row, column, zone)
    if kind == "basal":
        return [basal(row, zone)]
    if kind == "bolus":
        return bolus(row, zone)
    return [glucose(row, column, zone)]


def csv_stream(source):
    if isinstance(source, bytes):
        return io.TextIOWrapper(io.BytesIO(source), encoding="utf-8-sig", newline="")
    return source.open(encoding="utf-8-sig", newline="")


def import_csv(
    paths,
    db,
    tz=None,
    series=None,
    *,
    receipt=None,
    confirm_capillary=False,
    isolate_hourly=False,
):
    try:
        zone = ImportClock(ZoneInfo(tz) if tz else None)
    except (ValueError, ZoneInfoNotFoundError):
        raise Invalid("Zona IANA desconocida.") from None
    if series is not None and not series.strip():
        raise Invalid("Serie vacía.")
    selected = series
    events, declared, counts = [], set(), {}
    matched = False
    for index, path in enumerate(paths, 1):
        seen = set()
        location = f"Archivo {index}, fila 1."
        try:
            with csv_stream(path) as stream:
                header = stream.readline()
                stream.seek(0)
                delimiter = ";" if header.count(";") > header.count(",") else ","
                reader = csv.reader(stream, delimiter=delimiter, strict=True)
                headers = [x.strip() for x in next(reader, [])]
                if not all(headers) or len(set(headers)) != len(headers):
                    raise Invalid("Cabecera duplicada o vacía.")
                spanish_sensor = set(headers) == ES_CGM.keys()
                headers = normalize_headers(headers)
                kinds, column = profile(headers)
                for values in reader:
                    if not values:
                        continue
                    location = f"Archivo {index}, fila {reader.line_num}."
                    if len(values) != len(headers):
                        raise Invalid("Número de columnas incorrecto.")
                    row = {key: v.strip() for key, v in zip(headers, values)}
                    for key, value in row.items():
                        if (
                            key
                            not in {"Serial Number", "Event ID", "Type", "Description"}
                            and value == "NA"
                        ):
                            row[key] = ""
                    serial = row.get("Serial Number")
                    if serial == "":
                        raise Invalid("Falta la serie de la bomba.")
                    if serial is None:
                        serial = series or ""
                    if selected is None:
                        selected = serial
                    if selected != serial and series is None:
                        raise Invalid(
                            "Hay varias bombas. Seleccione una serie con --series."
                        )
                    if selected != serial:
                        # Mixed files can contain future types we cannot classify.
                        possible = kinds - {"carbs"}
                        kind = (
                            next(iter(possible))
                            if len(possible) == 1
                            else "other_series"
                        )
                    else:
                        if spanish_sensor and row["Description"].casefold() != "egv":
                            raise Invalid(
                                "Descripción MCG no admitida. Se requiere EGV."
                            )
                        kind = row_type(row, column, kinds)
                    if selected != serial or (
                        kind == "capillary"
                        and not (confirm_capillary and kinds == {"capillary"})
                    ):
                        counts.setdefault(
                            kind, {"new": 0, "repeated": 0, "excluded": 0}
                        )["excluded"] += 1
                        continue
                    matched = True
                    declared.update(kinds)
                    if kind == "capillary":
                        value = number(row["BG (mg/dL)"])
                        if not value:
                            raise Invalid("Cantidad no válida.")
                        at = timestamp(row["Event Date Time"], zone)
                        parsed = [
                            Event(
                                kind,
                                at,
                                {
                                    "unit": "mg/dL",
                                    "value": value,
                                    "origin": "tandem_source_csv",
                                },
                                (at,),
                            )
                        ]
                    else:
                        parsed = parse_row(row, column, zone, kind)
                    for event in parsed:
                        declared.add(event.kind)
                        counts.setdefault(
                            event.kind, {"new": 0, "repeated": 0, "excluded": 0}
                        )
                        if event.identity[0] == "composite":
                            key = (event.kind, event.identity)
                            if key in seen:
                                raise Invalid(
                                    "Identidad ambigua de evento sin ID en el mismo archivo."
                                )
                            seen.add(key)
                        event.location = location
                        events.append(event)
        except Invalid as exc:
            raise Invalid(f"{location} {exc}") from None
        except (csv.Error, UnicodeError, OSError):
            raise Invalid(f"{location} No se pudo leer el CSV UTF-8.") from None
    if not matched or not events:
        raise Invalid("Sin registros importables para la serie elegida.")
    return save(
        db,
        selected,
        declared,
        events,
        counts,
        receipt=receipt,
        local_zone=zone.used_zone,
        isolate_hourly=isolate_hourly,
    )
