"""Shared diary operations for the form and explicitly enabled MCP clients."""

import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import store
from .dates import ImportClock, Invalid, timestamp
from .source_csv import Event

MEAL_FIELDS = {
    "first_course": "Primer plato",
    "second_course": "Segundo plato",
    "dessert": "Postre",
    "notes": "Observaciones",
}
MEAL_LIMIT = 500


def make(tag, mode, start, end="", *, zone="Europe/Madrid", opened=False, details=None):
    """For complete days both input dates are inclusive. Storage is always [start,end)."""
    if not re.fullmatch("[a-z0-9_-]{1,32}", tag):
        raise Invalid("Usa una etiqueta de 1 a 32 caracteres sin espacios ni acentos.")
    if mode not in ("point", "meal", "day", "interval"):
        raise Invalid("Tipo de anotación desconocido.")
    if mode in ("point", "meal"):
        if end or opened:
            raise Invalid("Un instante no admite fecha final.")
    elif bool(end) == opened:
        raise Invalid("Indica el final o marca que sigue en curso.")
    clock = ZoneInfo(zone) if isinstance(zone, str) else zone
    data = {"tag": tag, "origin": "local_context"}
    for key, value in (details or {}).items():
        if key not in MEAL_FIELDS or not isinstance(value, str) or "\x00" in value:
            raise Invalid("Detalle de comida no válido.")
        if len(value) > MEAL_LIMIT:
            raise Invalid("Cada campo de la comida admite hasta 500 caracteres.")
        if value.strip():
            if mode != "meal":
                raise Invalid(
                    "Los platos y observaciones requieren una comida con bolo."
                )
            data[key] = value.strip()
    if mode != "point":
        data["mode"] = mode
    if mode == "day":
        tz = clock.zone if isinstance(clock, ImportClock) else clock
        if not tz:
            raise Invalid("Falta la zona horaria del día completo.")
        data["tz"] = tz.key
        try:
            start = date.fromisoformat(start).isoformat() + "T00:00"
            if end:
                end = (
                    date.fromisoformat(end) + timedelta(days=1)
                ).isoformat() + "T00:00"
        except (OverflowError, ValueError):
            raise Invalid("Fecha de día completo no válida.") from None
    at = timestamp(start, clock)
    if opened:
        data["open_ended"] = True
    if end:
        data["end_at"] = timestamp(end, clock)
        if data["end_at"] <= at:
            raise Invalid("El final debe ser posterior al inicio.")
    return Event("diary", at, data, (at, tag))


def history_id(con):
    if con is None:
        raise Invalid("Primero importa tu historial de Tandem.")
    row = con.execute("SELECT series,secret FROM meta WHERE id=1").fetchone()
    if not row or not con.execute("SELECT 1 FROM events LIMIT 1").fetchone():
        raise Invalid("Primero importa tu historial de Tandem.")
    return hashlib.sha256(row[0].encode() + row[1]).digest()


@dataclass(frozen=True)
class Entry:
    id: int
    at: str
    payload: str
    revision: int

    @property
    def data(self):
        return json.loads(self.payload)


def entry_select(con):
    """Older histories have no revision table until the first local edit."""
    if con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='diary_revisions'"
    ).fetchone():
        return (
            "SELECT id,at,payload,coalesce(revision,0) FROM events "
            "LEFT JOIN diary_revisions USING(id) WHERE kind='diary'"
        )
    return "SELECT id,at,payload,0 FROM events WHERE kind='diary'"


def advance_revision(con, row_id):
    # SQLite can reuse the last id after deletion, even for an identical new entry.
    # Keep a counter without personal data, also on deletion, to invalidate old previews.
    con.execute(
        "CREATE TABLE IF NOT EXISTS diary_revisions(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL)"
    )
    return con.execute(
        "INSERT INTO diary_revisions VALUES(?,1) ON CONFLICT(id) DO UPDATE "
        "SET revision=revision+1 RETURNING revision",
        (row_id,),
    ).fetchone()[0]


class Journal:
    def __init__(self, path):
        self.path = path
        with store.reader(path) as con:
            self.expected = history_id(con)

    def check(self, con):
        if history_id(con) != self.expected:
            raise Invalid("Ha cambiado el historial. Vuelve a abrir el diario.")

    @contextmanager
    def write(self, previous):
        uri = self.path.resolve().as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True)) as con, con:
            con.execute("BEGIN IMMEDIATE")
            self.check(con)
            if previous:
                row = con.execute(
                    entry_select(con) + " AND id=?",
                    (previous.id,),
                ).fetchone()
                if not row or Entry(*row) != previous:
                    raise Invalid(
                        "La anotación ha cambiado. Actualiza la lista antes de continuar."
                    )
            yield con

    def entries(self):
        with store.reader(self.path) as con:
            self.check(con)
            return [
                Entry(*r)
                for r in con.execute(entry_select(con) + " ORDER BY at DESC,id DESC")
            ]

    def meals(self, start, end):
        with store.reader(self.path) as con:
            self.check(con)
            rows = con.execute(
                "SELECT at,payload FROM events WHERE kind='bolus' AND at>=? AND at<? ORDER BY at,id",
                (start, end),
            )
            return [(t, d) for t, p in rows if (d := json.loads(p)).get("carb_grams")]

    def save(self, event, previous=None):
        _, changed = self.save_entry(event, previous)
        return changed

    def save_entry(self, event, previous=None):
        """Return the exact committed entry and whether this was a new write."""
        if event.kind != "diary" or datetime.fromisoformat(event.at) > datetime.now(
            UTC
        ):
            raise Invalid("El inicio no puede estar en el futuro.")
        key = store.digest(event.identity)
        data = event.data
        payload = json.dumps(data, sort_keys=True, allow_nan=False)
        with self.write(previous) as con:
            if data.get("mode") == "meal":
                rows = con.execute(
                    "SELECT payload FROM events WHERE kind='bolus' AND at=?",
                    (event.at,),
                )
                if sum(bool(json.loads(r[0]).get("carb_grams")) for r in rows) != 1:
                    raise Invalid(
                        "Selecciona un bolo con hidratos que tenga una hora única."
                    )
            prior = con.execute(
                entry_select(con) + " AND identity=?",
                (key,),
            ).fetchone()
            if prior and (not previous or prior[0] != previous.id):
                if not previous and json.loads(prior[2]) == data:
                    return Entry(*prior), False
                raise Invalid(
                    "Ya existe esa etiqueta con el mismo inicio. Edita la anotación existente."
                )
            values = (key, event.at, data.get("end_at"), payload)
            if previous:
                row_id = previous.id
                con.execute(
                    "UPDATE events SET identity=?,at=?,until_at=?,payload=? WHERE kind='diary' AND id=?",
                    values + (previous.id,),
                )
            else:
                con.execute("INSERT OR IGNORE INTO declared(kind) VALUES ('diary')")
                row_id = con.execute(
                    "INSERT INTO events(kind,identity,at,until_at,payload) VALUES ('diary',?,?,?,?)",
                    values,
                ).lastrowid
            return Entry(row_id, event.at, payload, advance_revision(con, row_id)), True

    def delete(self, previous):
        with self.write(previous) as con:
            con.execute(
                "DELETE FROM events WHERE kind='diary' AND id=?", (previous.id,)
            )
            advance_revision(con, previous.id)
