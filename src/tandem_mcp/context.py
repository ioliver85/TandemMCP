"""Operator-controlled, structured local annotations."""

import csv
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field

from . import store
from .core import (
    DAY,
    ERROR,
    MIN,
    Options,
    Series,
    Tag,
    mean,
    rounded,
    stats,
    ticks,
)
from .dates import ImportClock, Invalid, timestamp, utc
from .diary import make
from .episodes import basal_rows
from .source_csv import Event, number
from .therapy import automatic, delivered

SETTINGS = {"basal_rate", "carb_ratio", "target_mg_dl", "correction_factor"}
FIELDS = {
    "diary": {"tag", "mode", "end_at", "open_ended"},
    "site_change": set(),
    "capillary": {"value"},
    "settings": {"profile", "segment"} | SETTINGS,
}


def parse(row, clock):
    kind = row["kind"]
    if kind not in FIELDS or any(
        v and k not in FIELDS[kind] | {"series", "at", "kind"} for k, v in row.items()
    ):
        raise Invalid(ERROR)
    if kind == "diary":
        state = row.get("open_ended", "").lower()
        mode = row.get("mode") or "point"
        if state not in ("", "true", "false") or mode == "meal":
            raise Invalid(ERROR)
        return make(
            row.get("tag", ""),
            mode,
            row["at"],
            row.get("end_at", ""),
            zone=clock,
            opened=state == "true",
        )
    at = timestamp(row["at"], clock)
    data = {"origin": "local_context"}
    key = (at,)
    if kind == "capillary":
        value = number(row.get("value"))
        if not value:
            raise Invalid(ERROR)
        data.update(value=value, unit="mg/dL")
    if kind == "settings":
        profile = row.get("profile", "")
        segment = row.get("segment", "")
        if not re.fullmatch("[A-Za-z0-9_-]{1,16}", profile) or not re.fullmatch(
            "([01][0-9]|2[0-3]):[0-5][0-9]", segment
        ):
            raise Invalid(ERROR)
        values = {k: number(row[k]) for k in SETTINGS if row.get(k)}
        if not values:
            raise Invalid(ERROR)
        data.update(profile=profile, segment=segment, **values)
        key += (profile, segment)
    return Event(kind, at, data, key)


def import_context(path, db, tz=None):
    events = []
    counts = {}
    series = None
    try:
        clock = ImportClock(ZoneInfo(tz) if tz else None)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(
                stream, delimiter=";" if ";" in stream.readline() else ",", strict=True
            )
            stream.seek(0)
            fields = reader.fieldnames or []
            if not {"series", "at", "kind"} <= set(fields) <= set.union(
                *FIELDS.values()
            ) | {"series", "at", "kind"} or len(fields) != len(set(fields)):
                raise Invalid(ERROR)
            for raw in reader:
                if None in raw or None in raw.values():
                    raise Invalid(ERROR)
                row = {k: v.strip() for k, v in raw.items()}
                if not row["series"] or series and series != row["series"]:
                    raise Invalid(ERROR)
                series = row["series"]
                event = parse(row, clock)
                event.location = f"Archivo 1, fila {reader.line_num}."
                events.append(event)
                counts.setdefault(event.kind, {"new": 0, "repeated": 0, "excluded": 0})
    except (csv.Error, UnicodeError, ValueError, ZoneInfoNotFoundError):
        raise Invalid("Contexto local inválido.") from None
    if not events:
        raise Invalid("Contexto local inválido.")
    return store.save(
        db, series, set(counts), events, counts, local_zone=clock.used_zone
    )


class Diary(Options):
    tag: Tag | None = None


class Capillary(Options):
    tolerance_minutes: int = Field(default=5, ge=0, le=15)


def diary(w):
    entries = [r for r in w.rows["diary"] if not w.o.tag or r.data["tag"] == w.o.tag]
    return {
        "count": len(entries),
        "entries": [r.public() for r in entries[: w.o.limit]],
    }


def capillary(w):
    pairs = []
    values = w.rows["capillary"]
    for row in values:
        match = w.numeric.nearest(row.at, w.o.tolerance_minutes * MIN)
        if match:
            pairs.append(
                {
                    "at": utc(row.at),
                    "origin": row.data["origin"],
                    "value": row.value,
                    "sensor_at": utc(match.at),
                    "sensor": match.value,
                    "difference": rounded(row.value - match.value),
                    "offset_minutes": rounded((match.at - row.at) / MIN),
                }
            )
    return {
        "count": len(values),
        "matched": len(pairs),
        "unmatched": len(values) - len(pairs),
        "mean_difference": mean(p["difference"] for p in pairs),
        "pairs": pairs[: w.o.limit],
    }


def sites(w):
    changes = w.rows["site_change"]
    days = []
    for i in range(3):
        readings = Series()
        expected = 0
        boluses = []
        basal = []
        periods = []
        for j, r in enumerate(changes):
            start = r.at + i * DAY
            end = min(start + DAY, changes[j + 1].at if j + 1 < len(changes) else w.b)
            if start >= end:
                continue
            periods.append({"start": utc(start), "end": utc(end)})
            expected += sum(1 for _ in ticks(start, end))
            readings.extend(w.glucose.between(start, end))
            boluses.extend(w.bolus.between(start, end))
            basal.extend(x["units"] for _, x in basal_rows(w, start, end))
        days.append(
            {
                "day": i + 1,
                "metrics": stats(readings, expected, w.o, origin=w.a),
                "count": len(periods),
                "periods": periods[: w.o.limit],
                "bolus_units": delivered(boluses),
                "automatic_count": sum(map(automatic, boluses)),
                "basal_units": rounded(sum(basal)) if basal else None,
                "basal_intervals": len(basal),
            }
        )
    return {"changes": len(changes), "days": days}


TOOLS = {
    "get_diary": (
        Diary,
        diary,
        "Anotaciones solapadas por etiqueta. end_at exclusivo, open_ended indica que sigue en curso.",
        "Overlapping diary entries by tag. Exclusive end_at, open_ended indicates an ongoing event.",
    ),
    "compare_capillary": (
        Capillary,
        capillary,
        "Glucemia capilar menos sensor cercano",
        "Capillary glucose minus nearest sensor reading",
    ),
    "analyze_site_changes": (
        Options,
        sites,
        "Primeros tres días por cambio anotado",
        "First three days per recorded site change",
    ),
}
