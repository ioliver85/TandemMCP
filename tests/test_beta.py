import sqlite3
from zipfile import ZipFile

import pytest

from tandem_mcp.dates import Invalid
from tandem_mcp.source_csv import import_csv
from tandem_mcp.store import reader, status
from tandem_mcp.watch import Watcher

MCG = "Tipo de dispositivo,Número de serie,Descripción,Fecha y hora del caso,Lecturas (mg/dl)\n"
ROW = "Test,A,EGV,2026-01-03T11:03:00,125\n"
BASAL = b"Timestamp,Commanded Basal Dose (units of insulin)\n2026-01-03T11:03,0.12\n"
ZONE = "Europe/Madrid"


def snapshot(db):
    with reader(db) as con:
        return status(con)


@pytest.mark.parametrize(
    "data",
    [
        BASAL,
        (MCG + ROW).encode(),
        b"Completion Date Time,Insulin Delivered\n2026-01-03T11:03,1\n",
        b"Timestamp,Insulin Delivered,Bolex Start Date Time\n2026-01-03T11:03Z,1,2026-01-03T11:04\n",
        (
            "Serial Number,Event Date,"
            + ",".join(f"{h:02d}" for h in range(24))
            + "\nA,2026-01-03,0.5"
            + "," * 23
        ).encode(),
    ],
)
def test_local_times_lock_zone_atomically(tmp_path, data):
    db = tmp_path / "test.db"
    import_csv([data], db, ZONE)
    before = snapshot(db)
    with pytest.raises(Invalid, match="zona"):
        import_csv([data], db, "UTC", receipt="wrong")
    assert snapshot(db) == before
    with reader(db) as con:
        assert con.execute("SELECT COUNT(*) FROM downloads").fetchone()[0] == 0
    import_csv([data], db, ZONE)
    assert snapshot(db)["data_types"] == before["data_types"]


def test_explicit_times_do_not_set_or_change_zone(tmp_path):
    db = tmp_path / "test.db"
    explicit = BASAL.replace(b"11:03", b"11:03+01:00")
    import_csv([explicit], db, "UTC")
    assert import_csv([BASAL], db, ZONE)["counts"]["basal"]["repeated"] == 1
    assert (
        import_csv([explicit], db, "America/New_York")["counts"]["basal"]["repeated"]
        == 1
    )


def test_legacy_db_upgrade(tmp_path):
    db = tmp_path / "test.db"
    import_csv([BASAL], db, ZONE)
    with sqlite3.connect(db) as con:
        con.execute("DROP TABLE IF EXISTS import_zone")
    assert import_csv([BASAL], db, ZONE)["counts"]["basal"]["repeated"] == 1
    with pytest.raises(Invalid, match="zona"):
        import_csv([BASAL], db, "UTC")


def test_ignore_other_pump_before_event_validation(tmp_path):
    data = (MCG + "Test,B,Unknown,bad,bad\n" + ROW).encode()
    result = import_csv([data], tmp_path / "test.db", ZONE, "A")
    assert result["counts"]["glucose"] == {"new": 1, "repeated": 0, "excluded": 1}


@pytest.mark.parametrize("label", ["MCG", "CGM", "Glucose", "Unknown"])
def test_only_spanish_egv(tmp_path, label):
    db = tmp_path / "test.db"
    with pytest.raises(Invalid):
        import_csv([(MCG + ROW + ROW.replace("EGV", label)).encode()], db, ZONE)
    assert not db.exists()


def test_repeat_zip_must_check_explicit_series(tmp_path):
    db = tmp_path / "test.db"
    with ZipFile(tmp_path / "data.zip", "w") as archive:
        archive.writestr("a.csv", MCG + ROW + ROW.replace(",A,", ",B,"))

    def scan(series):
        w = Watcher(tmp_path, db, ZONE, series)
        assert not w.scan(0)
        return w.scan(11)[0]["status"]

    assert scan("A") == "imported"
    before = snapshot(db)
    assert scan("B") == "rejected"
    assert scan("A") == "duplicate"
    assert snapshot(db) == before
