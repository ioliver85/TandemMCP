"""Observed excursions. Never infer the cause or bridge missing samples."""

from collections import defaultdict
from typing import Literal

from pydantic import Field

from .core import (
    DAY,
    ERROR,
    HOUR,
    MIN,
    STEP,
    Hour,
    Options,
    Tag,
    instant,
    mean,
    rounded,
    stats,
    ticks,
)
from .dates import Invalid, utc


class EpisodeOptions(Options):
    kind: Literal["low", "high", "both"] = "both"
    min_minutes: int = Field(default=0, ge=0, le=1440)
    prior_hours: int = Field(default=3, ge=1, le=12)
    rapid_rate: float = Field(default=3, gt=0)
    prolonged_minutes: int = Field(default=30, gt=0)


class Night(Options):
    night_start: Hour = 22
    night_end: Hour = 7
    tag: Tag | None = Field(
        default=None,
        description="Select nights by diary tag on the local starting date",
    )
    exclude_tag: bool = False
    min_duration_minutes: int = Field(default=0, ge=0)


def classify(row, o):
    if row.value is None:
        return None
    if row.value < o.low:
        return "low"
    if row.value > o.high:
        return "high"
    return None


def excursions(rows, o):
    i = 0
    while i < len(rows):
        first = rows[i]
        kind = classify(first, o)
        if not kind:
            i += 1
            continue
        j = i + 1
        extreme = first
        best = min if kind == "low" else max
        while (
            j < len(rows)
            and rows[j].at - rows[j - 1].at <= STEP * 1.5
            and classify(rows[j], o) == kind
        ):
            extreme = best(extreme, rows[j], key=lambda r: r.value)
            j += 1
        last = rows[j - 1]
        previous = (
            rows[i - 1]
            if i
            and first.at - rows[i - 1].at <= STEP * 1.5
            and rows[i - 1].value is not None
            else None
        )
        recovery = (
            rows[j]
            if j < len(rows)
            and rows[j].at - last.at <= STEP * 1.5
            and rows[j].value is not None
            and o.low <= rows[j].value <= o.high
            else None
        )

        def slope(a, b):
            return (
                rounded((b.value - a.value) / ((b.at - a.at) / MIN))
                if a and b and b.at > a.at
                else None
            )

        yield {
            "kind": kind,
            "start": utc(first.at),
            "last": utc(last.at),
            "samples": j - i,
            "observed_minutes": rounded((last.at - first.at) / MIN),
            "extreme": extreme.value,
            "extreme_at": utc(extreme.at),
            "entry_rate_per_min": slope(previous, first),
            "to_extreme_rate_per_min": slope(previous or first, extreme),
            "recovery_at": utc(recovery.at) if recovery else None,
            "recovery_rate_per_min": slope(extreme, recovery),
        }
        i = j


def basal_rows(w, a, b):
    previous_end = None
    for r in w.rows["basal"].between(a, b):
        if r.data["end_at"] > utc(b):
            continue
        for m in r.data["measures"]:
            if m["meaning"] == "delivered" and m["unit"] == "U":
                if previous_end and utc(r.at) < previous_end:
                    raise Invalid("Agregados basales solapados.")
                previous_end = r.data["end_at"]
                yield (
                    r.at,
                    {"at": utc(r.at), "end_at": r.data["end_at"], "units": m["value"]},
                )


def context(w, a, b, limit=100):
    boluses = w.bolus.between(a, b)
    basal = [row for _, row in basal_rows(w, a, b)]
    return {
        "boluses": [r.public() for r in boluses[-limit:]],
        "bolus_count": len(boluses),
        "basal": basal[-limit:],
        "basal_intervals": len(basal),
    }


def details(w):
    if w.b - w.a > DAY:
        raise Invalid(ERROR)
    return dict(
        curve=[r.public() for r in w.glucose],
        **context(w, w.a, w.b, w.o.limit),
        entries=[r.public() for r in w.rows["diary"][: w.o.limit]],
    )


def episodes(w):
    hits = [
        e
        for e in excursions(w.glucose, w.o)
        if w.o.kind in ("both", e["kind"]) and e["observed_minutes"] >= w.o.min_minutes
    ]
    shown = hits[: w.o.limit]
    for e in shown:
        t = instant(e["start"])
        a = max(w.a, t - w.o.prior_hours * HOUR)
        e["prior"] = dict(start=utc(a), **context(w, a, t, 5))
        e["rapid_entry"] = (
            abs(e["entry_rate_per_min"]) >= w.o.rapid_rate
            if e["entry_rate_per_min"] is not None
            else None
        )
        e["rapid_recovery"] = (
            abs(e["recovery_rate_per_min"]) >= w.o.rapid_rate
            if e["recovery_rate_per_min"] is not None
            else None
        )
        e["prolonged"] = e["observed_minutes"] >= w.o.prolonged_minutes
    return {
        "count": len(hits),
        "episodes": shown,
        "rapid_rate": w.o.rapid_rate,
        "prolonged_minutes": w.o.prolonged_minutes,
    }


def overnight(w):
    a, b = w.o.night_start, w.o.night_end
    if a == b:
        raise Invalid(ERROR)

    def key(t):
        local = w.local(t)
        if a < b:
            return local.date() if a <= local.hour < b else None
        if local.hour >= a:
            return local.date()
        if local.hour < b:
            return local.date() - DAY

    groups = defaultdict(list)
    slots = defaultdict(list)
    for t in ticks(w.a, w.b):
        if d := key(t):
            slots[d].append(t)
    for r in w.glucose:
        if d := key(r.at):
            groups[d].append(r)
    nights = []
    for d, ts in slots.items():
        if w.o.tag:
            anchor = w.local(ts[0]).replace(
                year=d.year,
                month=d.month,
                day=d.day,
                hour=a,
                minute=0,
                second=0,
                microsecond=0,
                fold=0,
            )
            if w.covers_tag(anchor) == w.o.exclude_tag:
                continue
        rows = groups[d]
        events = list(excursions(rows, w.o))
        lo = sum(e["kind"] == "low" for e in events)
        hi = len(events) - lo
        start, end = ts[0], min(ts[-1] + STEP, w.b)
        basal = list(basal_rows(w, start, end))
        clipped = key(start - MIN.resolution) == d or key(end) == d
        nights.append(
            {
                "date": d.isoformat(),
                "start": utc(start),
                "end": utc(end),
                "clipped": clipped,
                "metrics": stats(rows, len(ts), w.o, origin=w.a),
                "lows": lo,
                "highs": hi,
                "episodes": events[:5],
                "bolus_count": len(w.bolus.between(start, end)),
                "basal_units": rounded(sum(x["units"] for _, x in basal))
                if basal
                else None,
            }
        )
    observed = [n for n in nights if n["metrics"]["numeric"]]

    def group(low):
        subset = [n for n in observed if bool(n["lows"]) == low]
        return {
            "nights": len(subset),
            "mean_glucose": mean(n["metrics"]["mean"] for n in subset),
            "mean_bolus_count": mean(n["bolus_count"] for n in subset),
            "mean_coverage_pct": mean(n["metrics"]["coverage_pct"] for n in subset),
        }

    return {
        "nights_with_data": len(observed),
        "clipped_nights_with_data": sum(n["clipped"] for n in observed),
        "nights_with_low": sum(bool(n["lows"]) for n in observed),
        "nights_with_high": sum(bool(n["highs"]) for n in observed),
        "total_nights": len(nights),
        "with_low": group(True),
        "without_observed_low": group(False),
        "nights": nights[-w.o.limit :],
    }


TOOLS = {
    "find_glucose_episodes": (
        EpisodeOptions,
        episodes,
        "Episodios observados y contexto previo",
        "Observed excursions and prior context",
    ),
    "analyze_overnight": (
        Night,
        overnight,
        "Noches por fecha inicial local. Filtra por tag, duración mínima o excluye días etiquetados con exclude_tag.",
        "Nights by local starting date. Filter by tag, minimum duration or exclude tagged dates with exclude_tag.",
    ),
    "get_episode_context": (
        Options,
        details,
        "Curva, bolos y basal en hasta 24 h",
        "Curve, boluses and basal for up to 24 h",
    ),
}
