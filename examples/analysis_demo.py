"""Generate an offline review with two synthetic fortnights and no personal data."""

import math
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from tandem_mcp import store
from tandem_mcp.analysis import run
from tandem_mcp.context import import_context
from tandem_mcp.report import render
from tandem_mcp.source_csv import import_csv


def demo(folder):
    db = folder / "demo.db"
    start = datetime(2026, 1, 6, tzinfo=ZoneInfo("Europe/Madrid"))
    sensor = ["Serial Number,Timestamp,CGM Glucose Value (mg/dL)"]
    bolus = [
        "Serial Number,Completion Date Time,Bolus Type,Insulin Delivered,Carb Size"
    ]
    basal = ["Serial Number,Event Date," + ",".join(f"{h:02d}" for h in range(24))]
    for d in range(28):
        day = start + timedelta(days=d)
        basal.append(f"DEMO,{day.date()}," + ",".join(["0.5"] * 24))
        for h in [8, 14, 20]:
            bolus.append(f"DEMO,{(day + timedelta(hours=h)).isoformat()},Meal,2,35")
        if d % 2 == 0:
            bolus.append(
                f"DEMO,{(day + timedelta(hours=15)).isoformat()},Automatic,0.2,"
            )
        for i in range(288):
            h = i / 12
            x = 124 + 14 * math.cos(h * 1.7 + d * 0.5) + 9 * math.sin(3 * h + d)
            x += sum(
                (84 if d < 14 else 56) * math.exp(-(((h - m) / 0.9) ** 2))
                for m in (9, 15, 21)
            )
            if d % 3 == 0:
                x -= 72 * math.exp(-(((h - 3) / 0.6) ** 2))
            sensor.append(
                f"DEMO,{(day + timedelta(minutes=i * 5)).isoformat()},{round(x)}"
            )
    import_csv(
        ["\n".join(rows).encode() for rows in (sensor, bolus, basal)],
        db,
        "Europe/Madrid",
    )
    path = folder / "context.csv"
    path.write_text(
        "series,at,kind,profile,segment,carb_ratio\nDEMO,2026-01-21T11:00+01:00,settings,A,07:00,14\nDEMO,2026-01-29T11:00+01:00,settings,A,07:00,15\n"
    )
    import_context(path, db)
    with store.reader(db) as con:
        result = run(
            con,
            "prepare_clinical_review",
            (start + timedelta(days=14)).isoformat(),
            (start + timedelta(days=28)).isoformat(),
        )
    result["synthetic"] = True
    return render(result, "es")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        html = demo(Path(folder))
    output = Path("build")
    output.mkdir(exist_ok=True)
    (output / "demo.html").write_text(html, encoding="utf-8")
    print("build/demo.html")
