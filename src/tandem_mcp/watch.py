"""Operator-side local download watcher. Never imported by the MCP tools."""

import hashlib
import io
import os
import sqlite3
import stat
import sys
import time
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath

from .dates import Invalid
from .messages import message as translate
from .source_csv import import_csv
from .store import already_imported

MAX_BYTES = 32 * 1024 * 1024
MAX_MEMBERS = 128


def csv_members(content):
    """Read CSV members as bytes. Never use an archive member name as a disk path."""
    sources = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if (
                len(members) > MAX_MEMBERS
                or sum(m.file_size for m in members) > MAX_BYTES
            ):
                raise Invalid("ZIP demasiado grande o con demasiadas entradas.")
            for member in members:
                name = PureWindowsPath(member.filename)
                if (
                    name.anchor
                    or ".." in name.parts
                    or ":" in member.filename
                    or stat.S_ISLNK(member.external_attr >> 16)
                    or member.flag_bits & 1
                    or name.suffix.casefold() == ".zip"
                ):
                    raise Invalid(
                        "ZIP con ruta, enlace, cifrado o anidamiento no admitido."
                    )
                if member.is_dir() or name.suffix.casefold() != ".csv":
                    continue
                if name.name.casefold() == "bg.csv" or name.name.casefold().endswith(
                    "-bg.csv"
                ):
                    continue
                if member.compress_type not in (
                    zipfile.ZIP_STORED,
                    zipfile.ZIP_DEFLATED,
                ):
                    raise Invalid("Método de compresión no admitido.")
                sources.append(archive.read(member))
    except Invalid:
        raise
    except (
        zipfile.BadZipFile,
        RuntimeError,
        ValueError,
        EOFError,
        OSError,
        zlib.error,
        OverflowError,
    ):
        raise Invalid("ZIP dañado, incompleto o incompatible.") from None
    if not sources:
        raise Invalid("ZIP sin CSV de terapia o MCG.")
    return sources


def signature(info):
    # On Windows 3.12 lstat and fstat may report different ctimes after a rename.
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def snapshot(path, expected):
    with path.open("rb") as stream:
        if signature(os.fstat(stream.fileno())) != expected:
            return None
        content = stream.read(MAX_BYTES + 1)
    if signature(path.lstat()) != expected:
        return None
    if len(content) > MAX_BYTES:
        raise Invalid("La descarga supera 32 MiB.")
    if len(content) != expected[2]:
        return None
    return content


@dataclass
class Candidate:
    stamp: tuple
    since: float
    finished: bool = False


@dataclass
class Watcher:
    folder: Path
    db: Path
    tz: str | None = None
    series: str | None = None
    settle: float = 10
    isolate_hourly: bool = False
    pending: dict[Path, Candidate] = field(default_factory=dict, init=False)

    def scan(self, now=None):
        """One poll. A transient failure leaves the candidate available for retry."""
        if now is None:
            now = time.monotonic()
        results = []
        present = set()
        try:
            files = sorted(self.folder.iterdir())
        except OSError:
            return [{"status": "retry", "error": "Carpeta no disponible."}]
        for path in files:
            if path.name.startswith((".", "~")) or path.suffix.lower() not in {
                ".csv",
                ".zip",
                ".pdf",
            }:
                continue
            try:
                info = path.lstat()
                if (
                    not stat.S_ISREG(info.st_mode)
                    or getattr(info, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    continue
                present.add(path)
                stamp = signature(info)
                entry = self.pending.get(path)
                if entry is None or entry.stamp != stamp:
                    self.pending[path] = Candidate(stamp, now)
                    continue
                if entry.finished or now - entry.since < self.settle:
                    continue
                result = self.process(path, stamp)
                if result is None:
                    entry.since = now
                    continue
                entry.finished = True
                results.append(result)
            except (OSError, sqlite3.Error):
                results.append(
                    {
                        "status": "retry",
                        "error": "Archivo o base de datos no disponible.",
                    }
                )
        for path in self.pending.keys() - present:
            del self.pending[path]
        return results

    def process(self, path, stamp):
        try:
            if stamp[2] > MAX_BYTES:
                raise Invalid("La descarga supera 32 MiB.")
            content = snapshot(path, stamp)
            if content is None:
                return None
            receipt = hashlib.sha256(content).hexdigest()
            if already_imported(self.db, receipt, self.series):
                return {"status": "duplicate"}
            if path.suffix.casefold() == ".pdf":
                from .source_pdf import import_pdf

                result = import_pdf(
                    content, self.db, self.tz, self.series, receipt=receipt
                )
            else:
                sources = (
                    csv_members(content)
                    if path.suffix.casefold() == ".zip"
                    else [content]
                )
                result = import_csv(
                    sources,
                    self.db,
                    self.tz,
                    self.series,
                    receipt=receipt,
                    isolate_hourly=self.isolate_hourly,
                )
            if result is None:
                return {"status": "duplicate"}
            return {"status": "imported", **result}
        except Invalid as exc:
            return {"status": "rejected", "error": str(exc)}


def run(args):
    import json
    import logging
    from logging.handlers import RotatingFileHandler
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    if not (1 <= args.settle <= 86400 and 1 <= args.interval <= 86400):
        raise Invalid("Los tiempos deben estar entre 1 y 86400 segundos.")
    if args.tz is not None:
        try:
            ZoneInfo(args.tz)
        except (ValueError, ZoneInfoNotFoundError):
            raise Invalid("Zona IANA desconocida.") from None
    if args.series is not None and not args.series.strip():
        raise Invalid("Serie vacía.")
    if args.folder is None:
        args.folder = Path.home() / "Downloads" / "TandemMCP"
        args.folder.mkdir(parents=True, exist_ok=True)
    if not args.folder.is_dir():
        raise Invalid("No se encuentra la carpeta de exportaciones.")
    watcher = Watcher(
        args.folder, args.db, args.tz, args.series, args.settle, args.isolate_hourly
    )
    logger = logging.getLogger("tandem-watch")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if args.log:
        if args.db.name.casefold() in {"watch.log", "watch.log.1", "watch.log.2"}:
            raise Invalid("La base y el registro deben ser archivos distintos.")
        args.db.parent.mkdir(exist_ok=True, parents=True)
        handler = RotatingFileHandler(
            args.db.with_name("watch.log"),
            maxBytes=512 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
        logger.addHandler(handler)

    def report(event):
        if "error" in event:
            event = {**event, "error": translate(event["error"], args.lang)}
        message = json.dumps(event, ensure_ascii=False)
        if args.log:
            logger.info(message)
        if sys.stdout is not None:
            print(message, flush=True)

    try:
        if not args.once:
            report(
                {"status": "watching", "interval": args.interval, "settle": args.settle}
            )
        failed = False
        initial = True
        while True:
            for event in watcher.scan():
                report(event)
                if event["status"] in {"retry", "rejected"}:
                    failed = True
            if args.once and not initial:
                if any(not entry.finished for entry in watcher.pending.values()):
                    report(
                        {
                            "status": "pending",
                            "error": "Descarga aún en curso. Repetir la pasada.",
                        }
                    )
                    failed = True
                return 1 if failed else 0
            initial = False
            time.sleep(args.settle if args.once else args.interval)
    finally:
        if args.log:
            logger.removeHandler(handler)
            handler.close()
