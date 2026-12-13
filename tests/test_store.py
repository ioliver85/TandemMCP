import sqlite3

import pytest

from tandem_mcp.dates import Invalid
from tandem_mcp.source_csv import import_csv
from tandem_mcp.store import latest, page, reader, status

HEADER = "Serial Number,Timestamp,CGM Glucose Value (mg/dL)\n"
BASE = "P,2026-12-10T12:05Z,108\n"
OLD = "P,2026-12-10T12:00Z,99\n"


def load(tmp_path, content):
    file = tmp_path / "local.csv"
    file.write_text(content)
    return import_csv([file], tmp_path / "db", "Europe/Madrid")


def test_backfill_and_atomicity(tmp_path):
    load(tmp_path, HEADER + BASE)
    counts = load(tmp_path, HEADER + OLD + BASE)["counts"]["glucose"]
    assert counts == {"new": 1, "repeated": 1, "excluded": 0}
    assert load(tmp_path, HEADER + BASE + OLD)["counts"]["glucose"]["repeated"] == 2
    with reader(tmp_path / "db") as db:
        unchanged = status(db)
        assert unchanged["reading_count"] == 2
        assert latest(db)["reading"]["value"] == 108
        with pytest.raises(sqlite3.OperationalError):
            db.execute("DELETE FROM events")
    for content in [
        HEADER + "P,2026-12-11T12:00Z,88\n" + BASE.replace("108", "107"),
        HEADER.replace("mg/dL", "mmol/L") + BASE,
        HEADER + BASE.replace("P,", "X,"),
        HEADER + "P,2026-10-25T02:05,99",
        HEADER + "P,2026-03-29T02:05,99",
    ]:
        with pytest.raises(Invalid):
            load(tmp_path, content)
        with reader(tmp_path / "db") as db:
            assert status(db) == unchanged


def test_multiple_files(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text(HEADER + BASE)
    b.write_text(HEADER + OLD + BASE.replace("108", "110"))
    db = tmp_path / "db"
    with pytest.raises(Invalid, match="Archivo 2, fila 3"):
        import_csv([a, b], db)
    assert import_csv([a], db)["counts"]["glucose"]["new"] == 1
    with reader(db) as con:
        assert status(con)["reading_count"] == 1


def test_distinct_ids_and_conflict(tmp_path):
    header = "Event ID,Timestamp,Insulin Requested,Insulin Delivered\n"
    row = "A,2026-11-12T20:04Z,0.12,0.09\n"
    content = header + row + row.replace("A,", "B,")
    load(tmp_path, content)
    assert load(tmp_path, content)["counts"]["bolus"]["repeated"] == 2
    for conflict in [
        row.replace("0.12", "0.1"),
        row.replace("0.09", "0.12"),
        row.replace("04Z", "05Z"),
    ]:
        with pytest.raises(Invalid, match="Conflicto"):
            load(tmp_path, header + conflict)
    with reader(tmp_path / "db") as db:
        assert status(db)["data_types"]["bolus"]["count"] == 2


def test_ambiguous_identity(tmp_path):
    row = "2026-12-11T12:00Z,0.2\n"
    with pytest.raises(Invalid, match="ambigua"):
        load(tmp_path, "Timestamp,Insulin Delivered\n" + row + row)


def test_pagination_boundary(tmp_path):
    data = "".join(
        f"P,2026-12-{1 + i // 1440:02d}T{i // 60 % 24:02d}:{i % 60:02d}Z,100\n"
        for i in range(1001)
    )
    load(tmp_path, HEADER + data)
    with reader(tmp_path / "db") as db:
        args = (db, "2026-12-01T00:00Z", "2026-12-31T00:00Z", 1000)
        first = page(*args, None)
        assert len(first["readings"]) == 1000
        second = page(*args, first["next_cursor"])
        assert len(second["readings"]) == 1 and second["next_cursor"] is None
