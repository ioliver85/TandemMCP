"""Rebuild both README charts using a synthetic, isolated MCP timeline."""

import argparse
import asyncio
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from mcp import Client

from tandem_mcp.server import build
from tandem_mcp.source_csv import import_csv

ASSETS = Path(__file__).resolve().parents[1] / "docs" / "assets"
DAY = "2026-01-03T"
MADRID = ZoneInfo("Europe/Madrid")


def synthetic_sources():
    values = [
        110,
        109,
        108,
        109,
        113,
        118,
        124,
        134,
        143,
        147,
        153,
        158,
        160,
        166,
        169,
        170,
        168,
        163,
        159,
        156,
        149,
        143,
        136,
        135,
        132,
        130,
        127,
        123,
        119,
        118,
        114,
        112,
        113,
        111,
        113,
        115,
        117,
    ]
    glucose = "Timestamp,CGM Glucose Value (mg/dL)\n"
    for i, value in enumerate(values):
        hour, minute = divmod(i * 5, 60)
        glucose += f"{DAY}{20 + hour:02}:{minute:02},{value}\n"
    basal = "Timestamp,End Date Time,Basal Kind,Delivered Basal (U)\n"
    for hour, value in enumerate([0.45, 0.70, 0.35], 20):
        basal += f"{DAY}{hour}:00,{DAY}{hour + 1}:00,aggregate,{value}\n"
    bolus = f"Completion Date Time,Insulin Delivered\n{DAY}20:15,1.8\n{DAY}21:40,0.4\n"
    return [s.encode() for s in (glucose, basal, bolus)]


async def timeline():
    with TemporaryDirectory() as folder:
        db = Path(folder) / "demo.db"
        import_csv(synthetic_sources(), db, MADRID.key)
        async with Client(build(db)) as client:
            response = await client.call_tool(
                "get_therapy_timeline",
                {"start": DAY + "20:00+01:00", "end": DAY + "23:01+01:00"},
            )
            assert not response.is_error and response.structured_content
            events = response.structured_content["events"]
            assert len(events) == 42
            return events


def x(iso):
    local = datetime.fromisoformat(iso).astimezone(MADRID)
    return 174 + 4 * ((local.hour - 20) * 60 + local.minute)


def chart(events, es):
    def tr(en, spanish):
        return spanish if es else en

    def num(value):
        return str(value).replace(".", ",") if es else str(value)

    title = tr("Evening timeline", "Cronología de la tarde")
    note = tr("Synthetic data", "Datos sintéticos")
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="940" height="428" viewBox="0 0 940 428" role="img" aria-labelledby="title">',
        f'<title id="title">{title} · {note} · Europe/Madrid</title>',
        '<rect width="940" height="428" fill="#102c40" rx="18"/>',
        '<g font-family="Arial, sans-serif" fill="#f3f8fc" font-size="16">',
        f'<text x="26" y="40" font-weight="bold" font-size="23">{title}</text>',
        f'<text x="894" y="39" text-anchor="end" fill="#bad3e2">{note}    ·    Europe/Madrid</text>',
    ]
    for minute in range(0, 181, 30):
        pos = 174 + 4 * minute
        parts.extend(
            [
                f'<path d="M{pos} 68V378" stroke="#28485d"/>',
                f'<text x="{pos}" y="404" text-anchor="middle" fill="#bad3e2">{20 + minute // 60}:{minute % 60:02}</text>',
            ]
        )
    for y, name, unit in [
        (118, tr("Glucose", "Glucosa"), "mg/dL"),
        (241, "Basal", tr("Hourly total (U)", "Total horario (U)")),
        (335, tr("Boluses", "Bolos"), tr("U delivered", "U administradas")),
    ]:
        parts.extend(
            [
                f'<text x="24" y="{y}" font-weight="bold">{name}</text>',
                f'<text x="24" y="{y + 22}" fill="#bad3e2" font-size="15">{unit}</text>',
            ]
        )
    for reading in (100, 140, 180):
        y = 189 - (reading - 100) * 1.35
        parts.append(
            f'<path d="M174 {y}h720" stroke="#365569"/><text x="162" y="{y + 5}" text-anchor="end" fill="#bad3e2" font-size="14">{reading}</text>'
        )
    points = []
    for event in events:
        pos = x(event["occurred_at"])
        data = event["data"]
        if event["type"] == "glucose":
            points.append((pos, 189 - (data["value"] - 100) * 1.35))
        elif event["type"] == "basal":
            units = data["measures"][0]["value"]
            width = x(data["end_at"]) - pos
            height = units * 88
            parts.extend(
                [
                    f'<rect x="{pos + 2}" y="{283 - height}" width="{width - 4}" height="{height}" rx="4" fill="#8bbafc"/>',
                    f'<text x="{pos + width / 2}" y="275" text-anchor="middle" font-weight="bold" fill="#102c40">{num(units)} U</text>',
                ]
            )
        elif event["type"] == "bolus":
            units = data["delivered_units"]
            y = 373 - units * 32
            parts.append(
                f'<path d="M{pos} 373V{y}" stroke="#ffb169" stroke-width="5"/><circle cx="{pos}" cy="{y}" r="7" fill="#ffb169"/><text x="{pos + 15}" y="{y + 5}">{num(units)} U</text>'
            )
    poly = " ".join(f"{px},{py:.2f}" for px, py in points)
    parts.append(
        f'<polyline points="{poly}" fill="none" stroke="#74e4ca" stroke-width="3.5" stroke-linejoin="round"/>'
    )
    parts.extend(
        f'<circle cx="{px}" cy="{py:.2f}" r="3.2" fill="#74e4ca"/>' for px, py in points
    )
    return "\n".join([*parts, "</g>", "</svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = asyncio.run(timeline())
    for lang in ("en", "es"):
        path = ASSETS / f"timeline.{lang}.svg"
        content = chart(data, lang == "es")
        if args.check:
            if content != path.read_text("utf-8"):
                raise SystemExit(f"Out of date: {path.name}")
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
