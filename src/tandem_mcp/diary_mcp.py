"""Opt-in diary tools. Source imports and device controls are never exposed."""

import hmac
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from inspect import signature
from threading import Lock
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from mcp import types as protocol
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, StrictBool

from . import store
from .core import Tag
from .dates import Invalid
from .diary import MEAL_LIMIT, Entry, Journal, entry_select, make
from .messages import message

Mode = Literal["point", "day", "interval", "meal"]
Detail = Annotated[str, Field(max_length=MEAL_LIMIT)]
STALE = "Anotación desconocida o modificada. Consulta get_diary de nuevo."
CONFIRM = "Confirmación inválida o caducada. Solicita otra vista previa."
BAD_EDIT = "Revisa los campos que quieres cambiar y el final del periodo."
MADRID = "Europe/Madrid"


def input_dates(entry):
    """Recover the inclusive local dates from an exclusive end stored in UTC."""
    data = entry.data
    end = data.get("end_at")
    if data.get("mode") != "day":
        return entry.at, end
    zone = ZoneInfo(data["tz"])

    def day(at):
        return datetime.fromisoformat(at).astimezone(zone).date()

    return str(day(entry.at)), str(day(end) - timedelta(days=1)) if end else None


def event(tag, mode, start, end, opened, zone=MADRID, details=None):
    if end == "":
        raise Invalid(BAD_EDIT)
    if mode == "day" and end is None and not opened:
        end = start
    return make(tag, mode, start, end or "", opened=opened, zone=zone, details=details)


class DiaryTools:
    def __init__(self, path, lang):
        self.path = path
        self.lang = lang
        self.init_lock = Lock()
        self.delete_lock = Lock()
        self.pending = None
        self.journal = None

    @contextmanager
    def access(self):
        # Never block a reader on a writer that is waiting to commit.
        try:
            with self.init_lock:
                if self.journal is None:
                    self.journal = Journal(self.path)
            yield self.journal
        except Invalid as exc:
            raise ToolError(message(str(exc), self.lang)) from None
        except (OSError, sqlite3.Error, ValueError, OverflowError, KeyError, TypeError):
            raise ToolError(
                message("No se pudo acceder al diario local.", self.lang)
            ) from None

    def version(self, entry):
        content = store.digest(
            (entry.id, entry.at, entry.payload, entry.revision)
        ).encode()
        mac = hmac.digest(self.journal.expected, content, "sha256").hex()
        return f"{entry.id}.{mac}"

    def public(self, entry):
        return {"at": entry.at, **entry.data, "event_id": self.version(entry)}

    def identify(self, db, entries):
        """Use the same read snapshot as get_diary, including legacy annotations."""
        if not entries:
            return
        with self.access() as journal:
            journal.check(db)
            sql = entry_select(db) + " AND identity=?"
            for item in entries:
                row = db.execute(
                    sql,
                    (store.digest((item["at"], item["tag"])),),
                ).fetchone()
                if not row:
                    raise Invalid(STALE)
                item["event_id"] = self.version(Entry(*row))

    def resolve(self, event_id):
        if not re.fullmatch(r"[1-9][0-9]{0,18}\.[0-9a-f]{64}", event_id):
            raise Invalid(STALE)
        with store.reader(self.path) as db:
            self.journal.check(db)
            row = db.execute(
                entry_select(db) + " AND id=?",
                (event_id.split(".")[0],),
            ).fetchone()
        if not row or not hmac.compare_digest(event_id, self.version(Entry(*row))):
            raise Invalid(STALE)
        return Entry(*row)

    def save(self, request, status, previous=None):
        saved, changed = self.journal.save_entry(request, previous)
        return {
            "status": status if changed else "duplicate",
            "entry": self.public(saved),
        }

    def add_diary_event(
        self,
        tag: Tag,
        start: str,
        mode: Mode,
        end: str | None = None,
        open_ended: StrictBool = False,
        first_course: Detail = "",
        second_course: Detail = "",
        dessert: Detail = "",
        notes: Detail = "",
    ) -> dict[str, Any]:
        with self.access():
            details = {
                "first_course": first_course,
                "second_course": second_course,
                "dessert": dessert,
                "notes": notes,
            }
            return self.save(
                event(tag, mode, start, end, open_ended, details=details), "created"
            )

    def update_diary_event(
        self,
        event_id: str,
        tag: Tag | None = None,
        start: str | None = None,
        mode: Mode | None = None,
        end: str | None = None,
        open_ended: StrictBool | None = None,
        first_course: Detail | None = None,
        second_course: Detail | None = None,
        dessert: Detail | None = None,
        notes: Detail | None = None,
    ) -> dict[str, Any]:
        with self.access():
            old = self.resolve(event_id)
            data = old.data
            original_mode = data.get("mode", "point")
            mode = mode or original_mode
            first, last = input_dates(old)
            changes = {
                "first_course": first_course,
                "second_course": second_course,
                "dessert": dessert,
                "notes": notes,
            }
            if (
                all(x is None for x in (tag, start, end, open_ended, *changes.values()))
                and mode == original_mode
            ):
                raise Invalid(BAD_EDIT)
            if mode != original_mode:
                if start is None:
                    raise Invalid(BAD_EDIT)
            elif end is None and open_ended is not True:
                if data.get("open_ended") and open_ended is False:
                    raise Invalid(BAD_EDIT)
                end = (
                    start
                    if mode == "day" and first == last and start is not None
                    else last
                )
                if open_ended is None:
                    open_ended = data.get("open_ended", False)
            request = event(
                tag or data["tag"],
                mode,
                first if start is None else start,
                end,
                bool(open_ended),
                data.get("tz", MADRID),
                details={
                    k: data.get(k, "") if v is None else v for k, v in changes.items()
                },
            )
            return self.save(request, "updated", old)

    def close_diary_event(self, event_id: str, end: str) -> dict[str, Any]:
        with self.access():
            old = self.resolve(event_id)
            data = old.data
            if not data.get("open_ended"):
                raise Invalid("Solo se puede finalizar un periodo en curso.")
            first, _ = input_dates(old)
            request = event(
                data["tag"], data["mode"], first, end, False, data.get("tz", MADRID)
            )
            return self.save(request, "closed", old)

    def delete_diary_event(
        self, event_id: str, confirmation_token: str | None = None
    ) -> dict[str, Any]:
        with self.delete_lock, self.access() as journal:
            old = self.resolve(event_id)
            if confirmation_token is None:
                token = secrets.token_urlsafe(32)
                self.pending = (event_id, token, time.monotonic() + 300)
                return {
                    "status": "confirmation_required",
                    "entry": self.public(old),
                    "confirmation_token": token,
                    "expires_in_seconds": 300,
                }
            pending, self.pending = self.pending, None
            if (
                not pending
                or pending[0] != event_id
                or time.monotonic() >= pending[2]
                or not hmac.compare_digest(
                    pending[1].encode(), confirmation_token.encode()
                )
            ):
                raise Invalid(CONFIRM)
            journal.delete(old)
            return {"status": "deleted", "event_id": event_id}

    def register(self, server, tr):
        dates = tr(
            " Para day usa fechas AAAA-MM-DD inclusivas. Para el resto usa horas ISO con fecha y desfase o la hora local de Madrid. Usa open_ended para periodos abiertos.",
            " For day use inclusive YYYY-MM-DD dates. Otherwise use ISO timestamps with offsets or Madrid local time. Use open_ended for ongoing periods.",
        )
        dates += tr(
            " Solo para meal, first_course, second_course, dessert y notes admiten 500 caracteres cada uno. Al editar, omitir conserva y texto vacío borra.",
            " For meals only, first_course, second_course, dessert and notes allow 500 characters each. On update, omit to keep or send an empty string to clear.",
        )
        tools = [
            (
                self.add_diary_event,
                tr(
                    "Añadir al diario solo por petición del usuario. day sin fin dura un día. meal requiere la hora exacta de un único bolo con hidratos.",
                    "Add a diary entry only at user request. A day without an end lasts one day. A meal requires the exact time of a unique carb bolus.",
                )
                + dates,
            ),
            (
                self.update_diary_event,
                tr(
                    "Corregir los campos indicados de una anotación de get_diary. Para cambiar el modo indica también el nuevo inicio.",
                    "Correct selected fields of a get_diary entry. Changing mode also requires a new start.",
                )
                + dates,
            ),
            (
                self.close_diary_event,
                tr(
                    "Finalizar un periodo abierto de get_diary. end es el último día incluido o la fecha y hora de fin.",
                    "Close an ongoing get_diary entry. end is the last included date or the ending timestamp.",
                ),
            ),
            (
                self.delete_diary_event,
                tr(
                    "Primero omite confirmation_token y muestra la anotación al usuario. Solo tras su confirmación explícita repite con el código recibido en los siguientes 5 minutos.",
                    "First omit confirmation_token and show the entry to the user. Only after explicit user confirmation repeat with the returned token within 5 minutes.",
                ),
            ),
        ]
        for fn, description in tools:
            adding = fn == self.add_diary_event
            server.tool(
                description=description,
                annotations=protocol.ToolAnnotations(
                    readOnlyHint=False,
                    destructiveHint=not adding,
                    idempotentHint=adding,
                    openWorldHint=False,
                ),
            )(fn)
        return {fn.__name__: set(signature(fn).parameters) for fn, _ in tools}
