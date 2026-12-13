import sqlite3

import pytest

from tandem_mcp.dates import Invalid
from tandem_mcp.source_csv import import_csv
from tandem_mcp.store import reader, status

HEADER = b"Timestamp,CGM Glucose Value (mg/dL)\n"
ROW = b"2026-12-11T19:00Z,105\n"
LATER = b"2026-12-11T19:05Z,107\n"
CSV = HEADER + ROW


def snapshot(db):
    with reader(db) as con:
        return status(con)


def test_receipt_atomic(tmp_path):
    db = tmp_path / "test.db"
    import_csv([CSV], db, receipt="a")
    expected = snapshot(db)
    assert import_csv([CSV], db, receipt="a") is None
    with pytest.raises(Invalid, match="Conflicto"):
        import_csv([HEADER + LATER + ROW.replace(b"105", b"106")], db, receipt="b")
    assert snapshot(db) == expected
    with reader(db) as con:
        assert con.execute("SELECT COUNT(*) FROM imports").fetchone()[0] == 1
        assert con.execute("SELECT fingerprint FROM downloads").fetchall() == [("a",)]


def test_preexisting_history(tmp_path):
    db = tmp_path / "test.db"
    old = tmp_path / "manual.csv"
    old.write_bytes(CSV)
    import_csv([old], db)
    with sqlite3.connect(db) as con:
        con.execute("DROP TABLE IF EXISTS downloads")
    import_csv([HEADER + LATER], db, receipt="b")
    assert snapshot(db)["reading_count"] == 2


@pytest.fixture
def inbox(tmp_path):
    from tandem_mcp.watch import Watcher

    folder = tmp_path / "in"
    folder.mkdir()
    return Watcher(folder, tmp_path / "history.sqlite3", settle=3)


def states(watcher, now):
    return [result["status"] for result in watcher.scan(now)]


def test_wait_stable_and_restart(inbox):
    from tandem_mcp.watch import Watcher

    path = inbox.folder / "name.CSV"
    path.write_bytes(HEADER)
    (inbox.folder / "download.csv.crdownload").write_bytes(CSV)
    (inbox.folder / "~$file.csv").write_bytes(CSV)
    (inbox.folder / "directory.csv").mkdir()
    assert states(inbox, 1) == []
    path.write_bytes(CSV)
    assert states(inbox, 4) == []
    assert states(inbox, 6) == []
    assert not inbox.db.exists()
    assert states(inbox, 7) == ["imported"]
    assert states(inbox, 8) == []
    assert path.read_bytes() == CSV
    expected = snapshot(inbox.db)
    path.rename(inbox.folder / "copy.csv")
    restart = Watcher(inbox.folder, inbox.db, settle=3)
    assert states(restart, 10) == []
    assert states(restart, 14) == ["duplicate"]
    assert snapshot(inbox.db) == expected


def test_recover_and_no_private_details(inbox):
    path = inbox.folder / "PERSONAL.csv"
    path.write_bytes(HEADER + b"PRIVATE,1234567\n")
    states(inbox, 1)
    (result,) = inbox.scan(5)
    assert result["status"] == "rejected"
    assert all(
        v not in str(result)
        for v in ("PERSONAL", "PRIVATE", "1234567", str(inbox.folder))
    )
    assert not inbox.db.exists()
    assert states(inbox, 8) == []
    path.write_bytes(CSV)
    states(inbox, 10)
    assert states(inbox, 13) == ["imported"]
    path.write_bytes(HEADER + LATER)
    states(inbox, 16)
    assert states(inbox, 19) == ["imported"]
    assert snapshot(inbox.db)["reading_count"] == 2


def test_lock_then_retry(inbox, monkeypatch):
    from tandem_mcp import watch

    (inbox.folder / "data.csv").write_bytes(CSV)
    states(inbox, 0)
    with monkeypatch.context() as patch:

        def locked(*args, **kwargs):
            raise sqlite3.OperationalError("sensitive path")

        patch.setattr(watch, "import_csv", locked)
        assert states(inbox, 4) == ["retry"]
    assert states(inbox, 10) == ["imported"]


def test_series_and_timezone(inbox):
    inbox.tz = "Europe/Madrid"
    inbox.series = "0001"
    (inbox.folder / "multi.csv").write_bytes(
        b"Serial Number,"
        + HEADER
        + b"0001,2026-12-11T20:00,114\n0002,2026-12-11T20:00,100\n"
    )
    states(inbox, 0)
    assert states(inbox, 5) == ["imported"]
    data = snapshot(inbox.db)
    assert data["reading_count"] == 1 and data["first_measurement_at"].startswith(
        "2026-12-11T19:00"
    )


def archive(path, entries):
    from zipfile import ZIP_DEFLATED, ZipFile

    with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
        for name, content in entries.items():
            z.writestr(name, content)


def test_archive(inbox):
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures/tandem-synthetic.csv"
    inbox.tz = "Europe/Madrid"
    path = inbox.folder / "Download.ZIP"
    archive(
        path,
        {
            "day/f.csv": fixture.read_bytes(),
            "day/report-BG.csv": b"capillary",
            "readme.txt": b"note",
        },
    )
    original = path.read_bytes()
    states(inbox, 1)
    assert states(inbox, 4) == ["imported"]
    assert snapshot(inbox.db)["data_types"]["bolus"]["count"] == 2
    assert path.read_bytes() == original and list(inbox.folder.iterdir()) == [path]


def test_atomic_zip_and_recovery(inbox):
    import_csv([CSV], inbox.db)
    before = snapshot(inbox.db)
    path = inbox.folder / "data.zip"
    archive(path, {"a.csv": HEADER + LATER, "b.csv": CSV.replace(b"105", b"104")})
    states(inbox, 0)
    assert states(inbox, 4) == ["rejected"]
    assert snapshot(inbox.db) == before
    archive(path, {"a.csv": HEADER + LATER, "b.csv": CSV, "other.txt": b"updated"})
    states(inbox, 5)
    assert states(inbox, 9) == ["imported"]
    assert snapshot(inbox.db)["reading_count"] == 2


@pytest.mark.parametrize(
    "entry", ["../outside.csv", "C:/data.csv", "/abs.csv", "nested.zip", "foo.txt"]
)
def test_invalid_zip(inbox, entry):
    archive(inbox.folder / "test.zip", {entry: CSV})
    states(inbox, 1)
    assert states(inbox, 5) == ["rejected"]
    assert not inbox.db.exists()


def test_size_and_number_limits(inbox, monkeypatch):
    from tandem_mcp import watch

    monkeypatch.setattr(watch, "MAX_BYTES", 512)
    monkeypatch.setattr(watch, "MAX_MEMBERS", 1)
    archive(inbox.folder / "too_many.zip", {"a.csv": CSV, "b.csv": CSV})
    archive(inbox.folder / "too_big.zip", {"a.csv": HEADER + ROW * 100})
    (inbox.folder / "large.csv").write_bytes(HEADER + ROW * 100)
    states(inbox, 0)
    assert states(inbox, 4) == ["rejected"] * 3
    assert not inbox.db.exists()


def test_continue_after_broken_download(inbox):
    (inbox.folder / "a.zip").write_bytes(b"not a zip")
    (inbox.folder / "b.csv").write_bytes(CSV)
    states(inbox, 1)
    assert states(inbox, 4) == ["rejected", "imported"]
    assert snapshot(inbox.db)["reading_count"] == 1


def test_once_log_and_defaults(tmp_path, monkeypatch, capsys):
    import sys
    from pathlib import Path

    from tandem_mcp.cli import main

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    db = tmp_path / "test.sqlite3"
    args = ["tandem-mcp", "watch", "--once", "--settle", "1", "--db", str(db), "--log"]
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 0
    folder = tmp_path / "Downloads" / "TandemMCP"
    assert folder.is_dir()
    (folder / "PERSONAL.csv").write_bytes(CSV)
    (folder / "SECRET.zip").write_bytes(b"corrupted")
    assert main() == 1
    log = (tmp_path / "watch.log").read_text(encoding="utf-8")
    assert "imported" in log and "rejected" in log
    assert "SECRET" not in log and "PERSONAL" not in log and str(tmp_path) not in log
    assert "SECRET" not in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", args + ["--tz", "Wrong/Zone"])
    assert main() == 2
    monkeypatch.setattr(sys, "argv", args + ["--interval", "0"])
    assert main() == 2


def test_download_changes_during_read(inbox, monkeypatch):
    from tandem_mcp import watch

    path = inbox.folder / "changing.csv"
    path.write_bytes(CSV)
    states(inbox, 0)
    with monkeypatch.context() as patch:
        patch.setattr(watch, "snapshot", lambda *_: None)
        assert states(inbox, 4) == []
    assert states(inbox, 5) == []
    assert not inbox.db.exists()
    assert states(inbox, 8) == ["imported"]


def test_zip_crc(inbox):
    from zipfile import ZipFile

    path = inbox.folder / "damaged.zip"
    with ZipFile(path, "w") as archive_file:
        archive_file.writestr("a.csv", CSV)
        archive_file.writestr("b.csv", HEADER + LATER)
    path.write_bytes(path.read_bytes().replace(b"107", b"108"))
    states(inbox, 0)
    assert states(inbox, 3) == ["rejected"]
    assert not inbox.db.exists()


def test_exclude_symlink_in_archive(inbox):
    from zipfile import ZipFile, ZipInfo

    path = inbox.folder / "link.zip"
    with ZipFile(path, "w") as archive_file:
        info = ZipInfo("link.csv")
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        archive_file.writestr(info, CSV)
    states(inbox, 0)
    assert states(inbox, 3) == ["rejected"]
    assert not inbox.db.exists()
