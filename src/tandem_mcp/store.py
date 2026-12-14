import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .dates import Invalid, timestamp, utc

SOURCE = "tandem_source_csv"
DEFAULT_TYPES = ("glucose", "basal", "bolus", "carbs")
SUPPORTED = DEFAULT_TYPES + (
    "diary",
    "site_change",
    "capillary",
    "settings",
    "bolus_settings",
    "basal_conflict",
)
PDF_TYPES = (
    "suspension",
    "sleep",
    "exercise",
    "alert",
    "pump_config",
    "pdf_summary",
    "maintenance",
    "profile_change",
    "manual_stop",
)
SUPPORTED += PDF_TYPES
TYPES = SUPPORTED

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    id INTEGER PRIMARY KEY CHECK(id=1), series TEXT NOT NULL, secret BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS import_zone (
    id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS imports (
    id INTEGER PRIMARY KEY, finished TEXT NOT NULL, counts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS downloads (fingerprint TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS declared (kind TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, identity TEXT NOT NULL,
    at TEXT NOT NULL, until_at TEXT, payload TEXT NOT NULL,
    UNIQUE(kind, identity)
);
CREATE INDEX IF NOT EXISTS by_kind ON events(kind, at);
CREATE INDEX IF NOT EXISTS by_time ON events(at);
"""


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


@contextmanager
def reader(path: Path):
    if not path.exists() or path.stat().st_size == 0:
        yield None
        return
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        yield db


def check_series(db, series):
    if db.execute("SELECT series FROM meta").fetchone()[0] != digest(series):
        raise Invalid("La base pertenece a otra serie.")


def already_imported(path: Path, receipt: str, series: str | None = None) -> bool:
    """Avoid parsing old downloads on restart. save() also checks under the write lock."""
    with reader(path) as db:
        if (
            db is None
            or not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='downloads'"
            ).fetchone()
        ):
            return False
        if series is not None:
            check_series(db, series)
        return (
            db.execute(
                "SELECT 1 FROM downloads WHERE fingerprint=?", (receipt,)
            ).fetchone()
            is not None
        )


def save(
    path: Path,
    series,
    declared,
    events,
    counts,
    *,
    receipt=None,
    local_zone=None,
    isolate_hourly=False,
):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
        db.execute(
            "INSERT OR IGNORE INTO meta VALUES (1, ?, ?)",
            (digest(series), secrets.token_bytes(32)),
        )
        check_series(db, series)
        if receipt is not None:
            # One transaction claims the download, saves all events and records the import.
            claimed = db.execute(
                "INSERT OR IGNORE INTO downloads VALUES (?)", (receipt,)
            )
            if claimed.rowcount == 0:
                return None
        if local_zone is not None:
            db.execute("INSERT OR IGNORE INTO import_zone VALUES (1, ?)", (local_zone,))
            if db.execute("SELECT name FROM import_zone").fetchone()[0] != local_zone:
                raise Invalid(
                    "La zona horaria no coincide con la del historial. Revise --tz."
                )
        db.executemany(
            "INSERT OR IGNORE INTO declared VALUES (?)", [(t,) for t in declared]
        )
        original_max = db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[
            0
        ]
        for event in events:
            key = (event.kind, digest(event.identity))
            record = (
                event.at,
                event.data.get("end_at"),
                json.dumps(event.data, sort_keys=True, allow_nan=False),
            )
            previous = db.execute(
                "SELECT at,until_at,payload FROM events WHERE kind=? AND identity=?",
                key,
            ).fetchone()
            if previous is None:
                db.execute(
                    "INSERT INTO events(kind,identity,at,until_at,payload) VALUES(?,?,?,?,?)",
                    key + record,
                )
                counts[event.kind]["new"] += 1
            elif previous == record:
                counts[event.kind]["repeated"] += 1
            elif (
                isolate_hourly
                and event.kind == "basal"
                and event.data["kind"] == "aggregate"
                and previous[:2] == record[:2]
                and datetime.fromisoformat(record[1])
                - datetime.fromisoformat(record[0])
                == timedelta(hours=1)
                and json.loads(previous[2])["kind"] == "aggregate"
                and db.execute(
                    "SELECT id FROM events WHERE kind=? AND identity=?", key
                ).fetchone()[0]
                <= original_max
            ):
                # Preserve both observations without counting the disputed total twice.
                data = {
                    "origin": SOURCE,
                    "end_at": record[1],
                    "stored": json.loads(previous[2])["measures"],
                    "incoming": event.data["measures"],
                }
                db.execute("INSERT OR IGNORE INTO declared VALUES ('basal_conflict')")
                changed = db.execute(
                    "INSERT OR IGNORE INTO events(kind,identity,at,until_at,payload) VALUES ('basal_conflict',?,?,?,?)",
                    (
                        digest((key, record)),
                        record[0],
                        record[1],
                        json.dumps(data, sort_keys=True),
                    ),
                )
                counts["basal"]["excluded"] += 1
                counts.setdefault(
                    "basal_conflict", {"new": 0, "repeated": 0, "excluded": 0}
                )["new" if changed.rowcount else "repeated"] += 1
            else:
                raise Invalid(
                    f"{event.location} Conflicto de contenido para el mismo registro."
                )
        finished = utc(datetime.now(UTC))
        db.execute(
            "INSERT INTO imports(finished,counts) VALUES (?,?)",
            (finished, json.dumps(counts)),
        )
    return {"last_import_at": finished, "counts": counts}


def availability(db, types):
    declared = (
        {row[0] for row in db.execute("SELECT kind FROM declared")} if db else set()
    )
    result = {}
    for kind in types:
        state = (
            "unsupported"
            if kind not in SUPPORTED
            else "imported"
            if kind in declared
            else "not_imported"
        )
        count, first, last = (
            db.execute(
                "SELECT count(*),min(at),max(at) FROM events WHERE kind=?", (kind,)
            ).fetchone()
            if db
            else (0, None, None)
        )
        result[kind] = {
            "status": state,
            "count": count,
            "first_at": first,
            "latest_at": last,
        }
    return result


def reading(at, payload):
    return dict(measured_at=at, source=SOURCE, **json.loads(payload))


def page(db, start, end, limit, cursor, types=None):
    history = types is None
    if history:
        types = ["glucose"]
    if not types or len(set(types)) != len(types) or set(types) - set(TYPES):
        raise Invalid("Filtro de tipos inválido.")
    if not 1 <= limit <= 1000:
        raise Invalid("Límite fuera de 1 a 1000.")
    start, end = timestamp(start, query=True), timestamp(end, query=True)
    if (
        not timedelta(0)
        < datetime.fromisoformat(end) - datetime.fromisoformat(start)
        <= timedelta(days=30)
    ):
        raise Invalid("El intervalo debe ser positivo y de hasta 30 días.")
    states = availability(db, types)
    response = {"data_types": states, "next_cursor": None}
    items = []
    if history:
        response.update(
            readings=items,
            first_measurement_at=states["glucose"]["first_at"],
            latest_measurement_at=states["glucose"]["latest_at"],
        )
    else:
        response["events"] = items
    if not db:
        if cursor is not None:
            raise Invalid("Cursor inválido.")
        return response

    secret, revision = db.execute(
        "SELECT secret,(SELECT max(id) FROM events) FROM meta"
    ).fetchone()
    if "diary" in types:
        # A local edit can change the order or membership without changing max(id).
        revision = (
            revision,
            digest(
                db.execute(
                    "SELECT id,at,payload FROM events WHERE kind='diary' ORDER BY id"
                ).fetchall()
            ),
        )

    def token(offset):
        query = json.dumps(
            [history, types, start, end, limit, revision, offset]
        ).encode()
        return f"{offset}." + hmac.digest(secret, query, "sha256").hex()

    offset = 0
    if cursor is not None:
        if not re.fullmatch(
            r"[0-9]{1,15}\.[0-9a-f]{64}", cursor
        ) or not hmac.compare_digest(token(int(cursor.split(".")[0])), cursor):
            raise Invalid("Cursor inválido o caducado. Reinicie la consulta.")
        offset = int(cursor.split(".")[0])
    markers = ",".join("?" for _ in types)
    rows = db.execute(
        f"""SELECT kind,at,payload FROM events
        WHERE kind IN ({markers}) AND at<? AND (at>=? OR until_at>?
          OR (kind='diary' AND json_extract(payload,'$.open_ended')=1))
        ORDER BY at,id LIMIT ? OFFSET ?""",
        (*types, end, start, start, limit + 1, offset),
    ).fetchall()
    for kind, at, payload in rows[:limit]:
        if history:
            items.append(reading(at, payload))
        else:
            data = reading(at, payload) if kind == "glucose" else json.loads(payload)
            items.append(
                {
                    "type": kind,
                    "occurred_at": at,
                    "source": data.get("origin", SOURCE),
                    "data": data,
                }
            )
    if len(rows) > limit:
        response["next_cursor"] = token(offset + limit)
    return response


def last_import(db):
    if not db:
        return None
    row = db.execute("SELECT finished FROM imports ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else None


def latest(db):
    row = (
        db.execute(
            "SELECT at,payload FROM events WHERE kind='glucose' ORDER BY at DESC LIMIT 1"
        ).fetchone()
        if db
        else None
    )
    return {
        "reading": reading(*row) if row else None,
        "last_import_at": last_import(db),
    }


def status(db):
    states = availability(db, TYPES)
    glucose = states["glucose"]
    return {
        "source": SOURCE,
        "first_measurement_at": glucose["first_at"],
        "latest_measurement_at": glucose["latest_at"],
        "reading_count": glucose["count"],
        "last_import_at": last_import(db),
        "data_types": states,
    }
