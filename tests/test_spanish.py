from zipfile import ZipFile

import pytest

from tandem_mcp.dates import Invalid
from tandem_mcp.source_csv import import_csv
from tandem_mcp.store import page, reader
from tandem_mcp.watch import Watcher

MCG = "Tipo de dispositivo,Número de serie,Descripción,Fecha y hora del caso,Lecturas (mg/dl)"
BOLUS = (
    "Tipo,Tipo de bolo,Método de suministro del bolo,Glucosa (mg/dl),Número de serie,"
    "Fecha y hora de finalización,Insulina suministrada,Alimento suministrado,"
    "Corrección suministrada,Descripción del estado de finalización,Fecha y hora de inicio del bolo,"
    "Fecha y hora de finalización del bolo,Insulina suministrada en bolo,"
    "Descripción del estado de finalización del bolo,Porcentaje estándar,Duración (minutos),"
    "Cantidad de carbohidratos,Objetivo de glucemia (mg/dl),Factor de corrección,I:C"
)


def test_spanish_zip(tmp_path):
    db = tmp_path / "history.sqlite3"
    files = {
        "MCG": MCG + "\nTest,S1,EGV,2026-01-03T11:03:00,125",
        "Glucosa": "Tipo de dispositivo,Número de serie,Descripción,Fecha y hora del caso,Glucosa (mg/dl),Nota\nTest,S1,GLUCOSA,2026-01-03T11:03:00,98,PRIVATE",
        "Dosis basales": "Tipo de dispositivo,Número de serie,Fecha y hora del caso,Dosis basal prescrita (unidades de insulina)\nTest,S1,2026-01-03T11:01:00,0.038",
        "Suministro basal por hora": "Número de serie,Fecha del evento,"
        + ",".join(map(str, range(24)))
        + "\nS1,2026-01-03,"
        + ",".join([""] * 11 + ["0.55"] + [""] * 12),
        "Bolo": BOLUS
        + "\nBolo,Posprandial/corrección,Extendido,120,S1,2026-01-03T11:04:00,1.8,1.6,0.2,Completo,2026-01-03T11:02:00,2026-01-03T11:30:00,0.6,Incompleto,50,45,19,100,55,12",
    }
    with ZipFile(tmp_path / "download.zip", "w") as archive:
        for name, value in files.items():
            archive.writestr(name + ".csv", value.encode("utf-8-sig"))
    watcher = Watcher(tmp_path, db, "Europe/Madrid")
    assert watcher.scan(0) == []
    (result,) = watcher.scan(11)
    assert result["status"] == "imported", result
    assert result["counts"]["capillary"]["excluded"] == 1
    with reader(db) as con:
        data = page(
            con,
            "2026-01-03T10:00Z",
            "2026-01-03T11:00Z",
            250,
            None,
            ["glucose", "basal", "bolus", "carbs"],
        )
    assert "PRIVATE" not in str(data) and "S1" not in str(data)
    aggregate, dose, cgm, bolus, carbs = [e["data"] for e in data["events"]]
    assert aggregate["end_at"].startswith("2026-01-03T11:00")
    assert aggregate["measures"] == [
        {"unit": "U", "value": 0.55, "meaning": "delivered"}
    ]
    assert dose["measures"] == [{"unit": "U", "value": 0.038, "meaning": "commanded"}]
    assert cgm["unit"] == "mg/dL" and cgm["value"] == 125
    assert bolus["bolus_type"] == "Posprandial/corrección"
    assert bolus["requested_units"] is None and bolus["delivered_units"] == 1.8
    assert bolus["started_at"] is None and bolus["time_kind"] == "completion"
    assert bolus["extended_started_at"].startswith("2026-01-03T10:02")
    assert bolus["extended_status"] == "Incompleto" and bolus["extended_units"] == 0.6
    assert carbs["grams"] == 19


@pytest.mark.parametrize(
    "kind,method,state",
    [
        ("Anular", "Estándar", "Usuario detenido"),
        ("Automático", "Automático", "Completo"),
        ("Posprandial", "Estándar", "Completo"),
        ("Corrección", "Estándar", "Completo"),
    ],
)
def test_spanish_bolus(tmp_path, kind, method, state):
    csv = (
        BOLUS
        + f"\nBolo,{kind},{method},,S1,2026-01-03T11:00:00,0.5,0,0.5,{state},,,,,100,0,0,,,"
    )
    result = import_csv([csv.encode()], tmp_path / "db", "Europe/Madrid")
    assert result["counts"]["bolus"]["new"] == 1


def test_spanish_dst_and_series(tmp_path):
    csv = (
        MCG + "\nTest,X,EGV,2026-10-25T02:05:00,111\nTest,Y,EGV,2026-10-25T03:05:00,124"
    )
    with pytest.raises(Invalid, match="ambigua"):
        import_csv([csv.encode()], tmp_path / "db", "Europe/Madrid")
    result = import_csv([csv.encode()], tmp_path / "db", "Europe/Madrid", "Y")
    assert result["counts"]["glucose"]["excluded"] == 1
