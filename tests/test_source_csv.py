import json

import pytest

from tandem_mcp.dates import Invalid
from tandem_mcp.source_csv import import_csv
from tandem_mcp.store import reader


def write(folder, content, name="input.csv"):
    path = folder / name
    path.write_text(content, encoding="utf-8-sig")
    return path


def rows(db):
    with reader(db) as con:
        return [
            (kind, at, json.loads(data))
            for kind, at, data in con.execute(
                "SELECT kind,at,payload FROM events ORDER BY at,id"
            )
        ]


def test_select_series(tmp_path):
    path = write(
        tmp_path,
        """Device Type;Serial Number;Description;Event Date Time;Readings (mmol/L)
Tandem;001;EGV;11/12/2026 20:10;6,3
Tandem;002;EGV;11/12/2026 20:10;7,3
Tandem;001;BG;11/12/2026 20:11;7,0
""",
    )
    db = tmp_path / "data.db"
    with pytest.raises(Invalid, match="serie"):
        import_csv([path], db, "Europe/Madrid")
    result = import_csv([path], db, "Europe/Madrid", "001")
    assert result["counts"]["glucose"]["excluded"] == 1
    assert len(rows(db)) == 1
    kind, at, data = rows(db)[0]
    assert kind == "glucose" and at.startswith("2026-12-11T19:10")
    assert data == {"unit": "mmol/L", "value": 6.3, "status": "numeric"}


@pytest.mark.parametrize("value", ["", "NaN", "inf", "desconocido", "-2"])
def test_bad_value(tmp_path, value):
    csv = write(
        tmp_path, f"Timestamp,CGM Glucose Value (mg/dL)\n2026-12-11T12:00Z,{value}"
    )
    with pytest.raises(Invalid, match="fila 2"):
        import_csv([csv], tmp_path / "db")


def test_separate(tmp_path):
    from pathlib import Path

    basal = write(
        tmp_path,
        "Device Type,Serial Number,Event Date Time,Commanded Basal Dose (units of insulin)\nTandem,TEST-009,2026-12-11T20:10,0.032",
    )
    bolus = Path(__file__).parent / "fixtures/bolus.csv"
    db = tmp_path / "db"
    import_csv([basal, bolus], db, "Europe/Madrid")
    data = rows(db)
    assert [r[0] for r in data] == ["basal", "bolus", "carbs", "bolus"]
    assert data[0][2]["measures"] == [
        {"value": 0.032, "meaning": "commanded", "unit": "U"}
    ]
    b = data[1][2]
    assert b["requested_units"] is None and b["delivered_units"] == 2.1
    assert b["time_kind"] == "completion" and b["started_at"] is None
    assert b["extended_units"] == 1.1 and b["extended_completed_at"].startswith(
        "2026-12-11T20:33"
    )
    assert b["food_units"] == 1.7 and b["correction_units"] == 0.4
    assert data[2][2]["grams"] == 27


@pytest.mark.parametrize("clock", [12, 24])
def test_hourly(tmp_path, clock):
    hours = [
        f"{h:02d}" if clock == 24 else f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"
        for h in range(24)
    ]
    values = [""] * 24
    values[23] = "0.41"
    file = write(
        tmp_path,
        "Serial Number,Event Date,"
        + ",".join(hours)
        + "\nA,2026-12-11,"
        + ",".join(values),
    )
    db = tmp_path / "db"
    import_csv([file], db, "Europe/Madrid")
    (event,) = rows(db)
    assert event[1].startswith("2026-12-11T22:00")
    assert event[2]["end_at"].startswith("2026-12-11T23:00")
    assert event[2]["measures"] == [
        {"value": 0.41, "unit": "U", "meaning": "delivered"}
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Timestamp,CGM Glucose Value (g/L)\n2026-12-11T12:00Z,10",
        "Timestamp,CGM Glucose Value (mg/dL)\n",
        "Timestamp,Insulin Delivered,Bolus Type\n2026-12-11T12:00Z,0.12,PRIVATE",
        "Timestamp,Basal Rate (U/h),Basal Kind\n2026-12-11T12:00Z,0.3,aggregate",
        "Timestamp,Timestamp,Insulin Delivered\na,b,2",
        "Timestamp,CGM Glucose Value (mg/dL)\n2026-12-11T12:00Z,109,88",
    ],
)
def test_bad_files(tmp_path, text):
    with pytest.raises(Invalid) as exc:
        import_csv([write(tmp_path, text)], tmp_path / "db")
    assert "PRIVATE" not in str(exc.value)


def test_two_basal_measures(tmp_path):
    file = write(
        tmp_path,
        "Timestamp,Scheduled Basal Rate (U/h),Delivered Basal (U)\n2026-12-11T12:00Z,0.4,0",
    )
    db = tmp_path / "db"
    import_csv([file], db)
    (event,) = rows(db)
    assert event[2]["measures"] == [
        {"value": 0.4, "unit": "U/h", "meaning": "scheduled"},
        {"value": 0, "unit": "U", "meaning": "delivered"},
    ]


def test_timezone_name(tmp_path):
    with pytest.raises(Invalid, match="Zona IANA"):
        import_csv([], tmp_path / "db", "Unknown/City")
