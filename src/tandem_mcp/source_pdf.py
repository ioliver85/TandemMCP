"""Read the combined Spanish mg/dL report. No patient header is persisted."""

import io
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from pypdf import PdfReader

from .dates import Invalid, timestamp
from .pdf_charts import detect
from .source_csv import Event
from .store import save

BAD = "PDF de Tandem no reconocido, incompleto o incoherente."
MONTHS = [
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sept",
    "oct",
    "nov",
    "dic",
]
DATE = r"(\d{1,2}) ([a-z]+) (\d{4})"
ORIGIN = "tandem_source_pdf"


def check(ok):
    if not ok:
        raise Invalid(BAD)


def calendar(day, month, year):
    return date(
        int(year), MONTHS.index("sept" if month == "sep" else month) + 1, int(day)
    )


def period(header):
    m = re.match(
        r"Resumen general (\d{1,2})(?: ([a-z]+)(?: (\d{4}))?)?\s*[-–]\s*" + DATE, header
    )
    check(m)
    a, month, year, b, mon, yr = m.groups()
    first = calendar(a, month or mon, year or yr)
    last = calendar(b, mon, yr)
    check(0 <= (last - first).days < 90)
    return first, last


def profiles(text):
    result = []
    for block in text.split("Configuración del perfil de la bomba - ")[1:]:
        title = block.splitlines()[0].strip()
        name = title.removesuffix(" Activo en la subida")
        check(re.fullmatch(r"[\w -]{1,32}", name))
        rows = re.findall(
            r"(?m)^(\d{1,2}):(\d\d) (\d+,\d+) 1:(\d+) 1:(\d+(?:,\d+)?) (\d+)\s*$", block
        )
        check(rows and len(rows) == len(re.findall(r"(?m)^\d+:", block)))
        total, insulin, carbs = re.search(
            r"Basal diario total: ([\d,]+) unidades Duración de insulina: (\d+) h Carbohidratos:\s*(Activado|Desactivado)",
            block,
        ).groups()
        total = Decimal(total.replace(",", "."))
        segments = []
        calculated = Decimal(0)
        prev = None
        basal = Decimal(0)
        for h, m, rate, cf, ratio, target in rows:
            minute = int(h) * 60 + int(m)
            check(
                int(m) < 60
                and minute < 1440
                and (minute > prev if prev is not None else minute == 0)
            )
            if prev is not None:
                calculated += basal * (minute - prev)
            prev = minute
            basal = Decimal(rate.replace(",", "."))
            segments.append(
                {
                    "profile": name,
                    "segment": f"{int(h):02}:{m}",
                    "basal_rate": float(basal),
                    "correction_factor": int(cf),
                    "carb_ratio": float(ratio.replace(",", ".")),
                    "target_mg_dl": int(target),
                    "programmed_daily_units": float(total),
                    "insulin_hours": int(insulin),
                    "carbs_enabled": carbs == "Activado",
                    "active_at_upload": title != name,
                }
            )
        calculated += basal * (1440 - prev)
        check(abs(calculated / 60 - total) <= Decimal("0.001"))
        result.extend(segments)
    check(result and len({(r["profile"], r["segment"]) for r in result}) == len(result))
    return result


def numbers(text):
    return [
        float(v.replace(",", "."))
        for v in re.findall(r"(?m)^[\d, ]+$", text)
        for v in v.split()
    ]


def config(text):
    out = {}

    def values(start, end, keys):
        section = text.split(start, 1)[-1].split(end, 1)[0]
        nums = numbers(section)
        if start in text and len(nums) == len(keys):
            out.update(zip(keys, nums))

    values(
        "Configuraciones generales",
        "Configuración de Control-IQ",
        ["max_bolus_u", "max_basal_u_h"],
    )
    values(
        "Configuración de Control-IQ",
        "Configuración de MCG",
        ["configured_weight_kg", "configured_daily_u", "insulin_hours", "target_mg_dl"],
    )
    for label, key in [
        ("Bolo rápido", "quick_bolus"),
        ("Control-IQ", "control_iq"),
        ("Alerta: Apagado automático", "auto_off"),
    ]:
        if m := re.search(r"(?m)^" + label + r" (Activado|Desactivado)", text):
            out[key] = m[1] == "Activado"
    out["sleep_schedules"] = [
        {
            "days_es": days.split(),
            "start": a.zfill(5),
            "end": b.zfill(5),
            "enabled": enabled == "Activado",
        }
        for days, a, b, enabled in re.findall(
            r"(?m)^([LMaiJVS D]+) \((\d{1,2}:\d\d) - (\d{1,2}:\d\d)\) (Activado|Desactivado)",
            text,
        )
    ]
    if all(
        s in text
        for s in (
            "Alerta de nivel alto\nActivado",
            "Alerta de nivel bajo\nActivado",
            "nunca repetir\nAlerta de nivel bajo",
            "cada min\nAlerta de subida -\nAlerta de descenso -\nFuera de alcance Activado",
        )
    ):
        values(
            "Configuración de MCG",
            "Alertas y recordatorios",
            ["high_mg_dl", "low_mg_dl", "low_repeat_min", "out_of_range_min"],
        )
        out["high_repeat"] = False
    if "Recordatorio de cambio de sitio Activado" in text:
        values("Alertas y recordatorios", "\f", ["low_insulin_u", "site_reminder_days"])
    check("control_iq" in out)
    return out


def summary(text, basal):
    out = {}

    def record(section, keys):
        vals = numbers(section)
        if len(vals) == len(keys):
            out.update(zip(keys, vals))

    record(
        text.split("Resumen de MCG")[-1].split("Comparación")[0],
        ["mean_mg_dl", "tir_pct", "cgm_pct", "sd_mg_dl", "cv_pct", "gmi_pct"],
    )
    iq = text.split("Resumen de Control-IQ")[-1].split("Resumen de insulina")[0]
    groups = re.findall(r"(?m)^(\d+) (\d+) (\d+)$", iq)
    if len(groups) == 4 and "Tiempo activo % d h" in iq and iq.count("% h min") == 3:
        for i, key in enumerate(["active", "off", "cgm_inactive", "pump_inactive"]):
            pct, a, b = map(int, groups[i])
            out[key + "_pct"] = pct
            out[key + "_minutes"] = (24 * a + b) * 60 if i == 0 else a * 60 + b
        record(
            iq.split(" ".join(groups[-1]))[-1],
            [
                "sleep_avg_hours",
                "sleep_weekly",
                "exercise_avg_hours",
                "exercise_weekly",
            ],
        )
    record(
        text.split("Resumen de insulina")[-1].split("Uso de bolo")[0],
        [
            "daily_u",
            "basal_pct",
            "basal_u",
            "bolus_pct",
            "bolus_u",
            "boluses_daily",
            "manual_pct",
            "manual_count",
            "automatic_pct",
            "automatic_count",
            "carbs_daily_g",
        ],
    )
    if "Llenado de cánula cada - d" in text:
        record(
            text.split("Llenado de cánula cada - d")[-1]
            .split("%")[0]
            .rsplit("\n", 1)[0],
            ["cartridge_days", "tube_days"],
        )
    rows = re.findall(r"(?m)^(\d+,\d+(?: \d+,\d+){11})\s*$", basal)
    if len(rows) == 4 and basal.count("Velocidad") == 2:
        for i, key in enumerate(["delivered_mean_u_h", "programmed_mean_u_h"]):
            out[key] = numbers(rows[i] + " " + rows[i + 2])
    return out


def parse(content, zone):
    doc = PdfReader(io.BytesIO(content), strict=True)
    check(not doc.is_encrypted and 1 <= len(doc.pages) <= 48)
    pages = [page.extract_text().strip() for page in doc.pages]
    ids = set(re.findall(r"n.º (\d{4,18}) Últimos ajustes", "\n".join(pages)))
    check(len(ids) == 1)
    series = ids.pop()
    headers = [t for t in pages if t.startswith("Configuración de la bomba ")]
    dates = {
        calendar(*re.match("Configuración de la bomba " + DATE, t).groups())
        for t in headers
    }
    check(
        len(dates) == 1
        and all("n.º " + series + " Últimos ajustes" in t for t in headers)
    )
    observed = dates.pop()
    entries = []

    def emit(kind, day, values, key=(), minute=0, precision="day"):
        at = timestamp(
            (
                datetime.combine(day, datetime.min.time()) + timedelta(minutes=minute)
            ).isoformat(),
            zone,
        )
        entries.append(
            Event(
                kind,
                at,
                {"origin": ORIGIN, "precision": precision, **values},
                (ORIGIN, at, *key),
            )
        )

    settings = "\n".join(headers)
    check(re.search(r"Objetivo de glucemia ?\(mg/dl\)", settings))
    for row in profiles(settings):
        emit("settings", observed, row, (row["profile"], row["segment"]))
    emit("pump_config", observed, config(settings))
    if not pages[0].startswith("Resumen general "):
        check(len(headers) == len(pages))
        return series, entries
    first, last = period(pages[0])
    charts = []
    alerts = {}
    for page, text in zip(doc.pages, pages):
        if not text.startswith("Cronograma diario "):
            continue
        check(
            period(text.replace("Cronograma diario", "Resumen general", 1))
            == (first, last)
        )
        for args, op in page.get_contents().operations:
            if op != b"Do":
                continue
            name = args[0]
            obj = page["/Resources"]["/XObject"][name]
            if obj.get("/Subtype") == "/Image" and obj["/Width"] > 1000:
                check(
                    obj["/Width"] == 2432
                    and 968 <= obj["/Height"] <= 973
                    and len(charts) < 90
                )
                charts.append((page, name))
        if "Alertas de MCG:" in text:
            alerts[page.page_number] = re.findall(
                r"([01]\d:[0-5]\d|2[0-3]:[0-5]\d) - MCG fuera de alcance", text
            )
    check(len(charts) == (last - first).days + 1)
    overview = summary(pages[0], "\n".join(t for t in pages if "Resumen basal" in t))
    omitted = 0
    candidates = Counter()
    matched = []
    for i, (page, name) in enumerate(charts):
        day = first + timedelta(days=i)
        start = datetime.combine(day, datetime.min.time())
        if (
            start.replace(tzinfo=zone).utcoffset()
            != (start + timedelta(days=1)).replace(tzinfo=zone).utcoffset()
        ):
            omitted += 1
            continue
        times = alerts.get(page.page_number, [])
        spans = detect(
            page.images[name].image, [int(t[:2]) * 60 + int(t[3:]) for t in times]
        )
        if spans is None:
            omitted += 1
            continue
        for kind, a, b in spans:
            if kind == "alert":
                key = (page.page_number, f"{a // 60:02}:{a % 60:02}")
                matched.append((key, day, a))
                candidates[key] += 1
                continue
            values = {"estimated": True}
            if b is not None:
                values["end_at"] = timestamp(
                    (start + timedelta(minutes=b)).isoformat(), zone
                )
                values["clipped_at_day_boundary"] = a == 0 or b == 1440
            emit(kind, day, values, minute=a, precision="chart")
    for (index, time), day, a in matched:
        if candidates[index, time] == 1 and alerts[index].count(time) == 1:
            emit(
                "alert",
                day,
                {"code": "cgm_out_of_range", "date_from_chart": True},
                minute=a,
                precision="minute",
            )
            alerts[index].remove(time)
    overview.update(
        period_start=str(first),
        period_end_inclusive=str(last),
        skipped_charts=omitted,
        unassigned_cgm_out_of_range_times=[
            t for times in alerts.values() for t in times
        ],
    )
    emit("pdf_summary", observed, overview, (str(first), str(last)))
    return series, entries


def import_pdf(content, db, tz, series=None, *, receipt=None):
    check(tz and content.startswith(b"%PDF-") and len(content) <= 32 * 1024 * 1024)
    try:
        pump, events = parse(content, ZoneInfo(tz))
    except Exception:  # noqa: BLE001 - malformed PDF errors can expose document content
        raise Invalid(BAD) from None
    if series is not None and pump != series:
        raise Invalid("La base pertenece a otra serie.")
    counts = {
        k: {"new": 0, "repeated": 0, "excluded": 0}
        for k in Counter(e.kind for e in events)
    }
    return save(db, pump, set(counts), events, counts, receipt=receipt, local_zone=tz)
