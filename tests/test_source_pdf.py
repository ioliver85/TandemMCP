"""Synthetic fixtures only. Do not retain source reports."""

import io

import pytest
from mcp import Client
from PIL import Image, ImageDraw
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)

from tandem_mcp import store
from tandem_mcp.dates import Invalid
from tandem_mcp.pdf_charts import detect
from tandem_mcp.server import build
from tandem_mcp.source_csv import import_csv
from tandem_mcp.source_pdf import import_pdf, period, profiles
from tandem_mcp.watch import Watcher

ZONE = "Europe/Madrid"


def test_isolated_total(tmp_path):
    from tandem_mcp.analysis import run

    db = tmp_path / "synthetic.db"
    header = "Serial Number,Event Date," + ",".join(f"{h:02d}" for h in range(24))

    def batch(value):
        return [(header + "\nDEMO,2026-01-02," + value + "," * 23).encode()]

    import_csv(batch("0"), db, ZONE)
    with pytest.raises(Invalid):
        import_csv(batch("0.1"), db, ZONE)
    result = import_csv(batch("0.1"), db, ZONE, isolate_hourly=True)
    assert result["counts"]["basal_conflict"]["new"] == 1
    with store.reader(db) as con:
        day = run(
            con,
            "analyze_control_iq",
            "2026-01-02T00:00+01:00",
            "2026-01-03T00:00+01:00",
        )
        assert (
            day["basal_units"] == 0
            and "basal_conflict_existing_total_retained" in day["warnings"]
        )


SETTINGS = """Configuración de la bomba 3 feb 2026 PRIVATE
n.º 999999 Últimos ajustes de la bomba
Configuración del perfil de la bomba - Demo Activo en la subida
Objetivo de glucemia (mg/dl)
0:00 0,500 1:100 1:10,0 110
12:00 0,250 1:120 1:15,0 100
Basal diario total: 9,000 unidades Duración de insulina: 5 h Carbohidratos:Activado
Configuraciones generales
Configuración de Control-IQ
Control-IQ Activado
L Ma (23:00 - 8:00) Activado
Configuración de MCG
"""


def chart():
    im = Image.new("RGB", (2432, 969), "white")
    draw = ImageDraw.Draw(im)
    draw.line((56, 739, 2295, 739), fill=(138, 138, 138))
    draw.rectangle((56, 716, 989, 737), fill=(226, 226, 226))
    draw.rectangle((70, 709, 98, 716), fill="black")
    draw.rectangle((1000, 748, 1034, 778), fill=(0, 86, 126))
    draw.rectangle((550, 755, 590, 775), fill=(246, 180, 180))
    draw.rectangle((1456, 716, 1642, 737), fill=(226, 226, 226))
    draw.rectangle((1456, 716, 1458, 738), fill="black")
    draw.rectangle((1484, 706, 1488, 722), fill="black")
    return im


def report():
    pdf = PdfWriter()
    for title in (
        "Resumen general 2-3 feb 2026",
        "Cronograma diario 2-3 feb 2026",
        SETTINGS,
    ):
        page = pdf.add_blank_page(640, 800)
        font = DictionaryObject(
            {
                NameObject("/" + k): NameObject("/" + v)
                for k, v in [
                    ("Type", "Font"),
                    ("Subtype", "Type1"),
                    ("BaseFont", "Helvetica"),
                    ("Encoding", "WinAnsiEncoding"),
                ]
            }
        )
        page["/Resources"][NameObject("/Font")] = DictionaryObject(
            {NameObject("/F"): font}
        )
        stream = DecodedStreamObject()
        content = (
            "BT /F 10 Tf 12 TL 10 760 Td "
            + " ".join(
                "<" + s.encode("cp1252").hex() + "> Tj T*" for s in title.splitlines()
            )
            + " ET"
        )
        if title.startswith("Cronograma"):
            obj = DecodedStreamObject()
            obj.update(
                {
                    NameObject("/Subtype"): NameObject("/Image"),
                    NameObject("/Width"): NumberObject(2432),
                    NameObject("/Height"): NumberObject(969),
                    NameObject("/ColorSpace"): NameObject("/DeviceRGB"),
                    NameObject("/BitsPerComponent"): NumberObject(8),
                }
            )
            obj.set_data(chart().tobytes())
            page["/Resources"][NameObject("/XObject")] = DictionaryObject(
                {NameObject("/I"): pdf._add_object(obj.flate_encode())}
            )
            content += " /I Do /I Do"
        stream.set_data(content.encode())
        page[NameObject("/Contents")] = pdf._add_object(stream)
    b = io.BytesIO()
    pdf.write(b)
    return b.getvalue()


def test_tables():
    a, b = profiles(SETTINGS)
    assert a["active_at_upload"] and b["basal_rate"] == 0.25
    assert b["segment"] == "12:00" and b["carb_ratio"] == 15
    with pytest.raises(Invalid):
        profiles(SETTINGS.replace("9,000", "8,000"))
    assert str(period("Resumen general 30 ene - 3 feb 2026")[0]) == "2026-01-30"
    assert detect(Image.new("RGB", (300, 200))) is None
    assert detect(Image.new("RGB", (2432, 969))) is None
    assert ("sleep", 0, 600) in detect(chart())
    assert ("exercise", 900, 1020) in detect(chart())


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_report_watch_mcp(tmp_path):
    db = tmp_path / "synthetic.db"
    folder = tmp_path / "in"
    folder.mkdir()
    pdf = report()
    path = folder / "demo.pdf"
    path.write_bytes(pdf)
    import_csv(
        [
            b"Timestamp,CGM Glucose Value (mg/dL)\n2026-02-02T03:00Z,109\n2026-02-02T13:00Z,123\n"
        ],
        db,
        ZONE,
        "999999",
    )
    for state in ("imported", "duplicate"):
        watch = Watcher(folder, db, ZONE, settle=1)
        assert not watch.scan(0)
        (result,) = watch.scan(2)
        assert result["status"] == state, result
    with pytest.raises(Invalid):
        import_pdf(pdf, db, ZONE, "000000")
    with pytest.raises(Invalid):
        import_pdf(b"%PDF-PRIVATE", db, ZONE)
    assert path.read_bytes() == pdf
    async with Client(build(db)) as c:
        period_args = {
            "start": "2026-02-02T00:00+01:00",
            "end": "2026-02-04T00:00+01:00",
        }

        async def call(name, **kwargs):
            result = await c.call_tool(name, period_args | kwargs)
            assert not result.is_error, result.content
            assert "PRIVATE" not in str(result.content)
            return result.structured_content

        settings = await call("get_pump_settings_history")
        assert settings["count"] == 2
        assert settings["pump_config"][0]["sleep_schedules"][0]["end"] == "08:00"
        assert settings["pdf_summary"][0]["skipped_charts"] == 0
        data = await call(
            "get_therapy_timeline",
            types=["profile_change", "sleep", "suspension", "exercise"],
        )
        assert len(data["events"]) == 8
        assert all(e["data"]["estimated"] for e in data["events"])
        stats = await call("get_glucose_metrics", options={"pump_mode": "sleep"})
        assert stats["metrics"]["mean"] == 109 and stats["warnings"]
        stats = await call(
            "get_glucose_metrics", options={"pump_mode": "sleep", "mode_after_hours": 6}
        )
        assert stats["metrics"]["mean"] == 123
    with store.reader(db) as con:
        assert store.status(con)["reading_count"] == 2
