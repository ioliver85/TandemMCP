"""Transparent day counts and historical matching, without forecasts."""

from collections import defaultdict
from statistics import median, pstdev
from typing import Literal

from pydantic import Field

from .core import (
    ERROR,
    HOUR,
    MIN,
    STEP,
    Filter,
    Hour,
    instant,
    mean,
    pct,
    rounded,
    stats,
)
from .dates import Invalid, utc
from .episodes import classify
from .therapy import automatic, delivered


class Similar(Filter):
    hour: Hour | None = None
    reference_at: str | None = None
    glucose_tolerance: float = Field(default=20, ge=0)
    glucose_min: float | None = None
    glucose_max: float | None = None
    trend: Literal["rising", "falling", "stable"] | None = None
    sd_max: float | None = Field(default=None, ge=0)
    carbs_min: float | None = Field(default=None, ge=0)
    carbs_max: float | None = Field(default=None, ge=0)
    bolus_min: float | None = Field(default=None, ge=0)
    bolus_max: float | None = Field(default=None, ge=0)
    automatic_min: int | None = Field(default=None, ge=0)
    prior_hours: int = Field(default=3, ge=1, le=12)
    follow_hours: int = Field(default=6, ge=1, le=6)


class Pattern(Filter):
    min_days: int = Field(default=3, ge=2, le=366)
    min_coverage_pct: float = Field(default=70, ge=0, le=100)


def attributes(w, r):
    a = r.at - w.o.prior_hours * HOUR
    prior = w.numeric.between(a, r.at + MIN.resolution)
    previous = prior.nearest(r.at - 15 * MIN, 3 * MIN)
    trend = None
    if previous:
        diff = r.value - previous.value
        trend = "rising" if diff > 5 else "falling" if diff < -5 else "stable"
    bol = w.bolus.between(a, r.at + MIN.resolution)
    return {
        "at": utc(r.at),
        "glucose": r.value,
        "trend": trend,
        "sd": rounded(pstdev(x.value for x in prior)) if len(prior) > 1 else None,
        "carbs": sum(
            x.data["carb_grams"] for x in bol if x.data["carb_grams"] is not None
        )
        if any(x.data["carb_grams"] is not None for x in bol)
        else None,
        "bolus": delivered(bol),
        "automatic": sum(map(automatic, bol)) if bol else None,
        "prior_truncated": a < w.a,
    }


def similar(w):
    o = w.o
    ranges = {
        k: (getattr(o, k + "_min"), getattr(o, k + "_max"))
        for k in ("glucose", "carbs", "bolus")
    }
    if any(a is not None and b is not None and a > b for a, b in ranges.values()):
        raise Invalid(ERROR)
    target = None
    if o.reference_at:
        target_at = instant(o.reference_at)
        if not w.a <= target_at < w.b:
            raise Invalid(ERROR)
        target = w.numeric.nearest(target_at)
        if not target:
            raise Invalid(ERROR)
    hour = (
        o.hour if o.hour is not None else (w.local(target.at).hour if target else None)
    )
    wanted = o.trend or (attributes(w, target)["trend"] if target else None)

    def fits(v, pair):
        lo, hi = pair
        return (lo is None or v is not None and lo <= v) and (
            hi is None or v is not None and v <= hi
        )

    matches = {}
    for row in w.numeric:
        local = w.local(row.at)
        day = local.date()
        if (
            hour is not None
            and local.hour != hour
            or not w.includes(row.at)
            or not fits(row.value, ranges["glucose"])
        ):
            continue
        if target and (
            day == w.local(target.at).date()
            or abs(row.value - target.value) > o.glucose_tolerance
        ):
            continue
        distance = abs(row.value - target.value) if target else 0
        if day in matches and distance >= matches[day][0]:
            continue
        info = attributes(w, row)
        if wanted and wanted != info["trend"]:
            continue
        if not fits(info["sd"], (None, o.sd_max)) or not fits(
            info["automatic"], (o.automatic_min, None)
        ):
            continue
        if any(not fits(info[k], ranges[k]) for k in ("carbs", "bolus")):
            continue
        matches[day] = (distance, row, info)
    examples = []
    lows = highs = 0
    complete = []
    for distance, r, info in sorted(matches.values(), key=lambda m: (m[0], m[1].at)):
        end = r.at + o.follow_hours * HOUR
        rows = w.numeric.between(r.at + MIN.resolution, end + MIN.resolution)
        bins = {(x.at - r.at - MIN.resolution) // STEP for x in rows}
        enough = (
            end < w.b
            and len(bins) >= 0.7 * 12 * o.follow_hours
            and bool(rows)
            and end - rows[-1].at <= STEP
        )
        after = {}
        for h in range(1, o.follow_hours + 1):
            t = r.at + h * HOUR
            near = rows.nearest(t) if t < w.b else None
            after[str(h)] = near.value if near else None
        if enough:
            complete.append(after)
            lows += any(x.value < o.low for x in rows)
            highs += any(x.value > o.high for x in rows)
        if len(examples) < min(o.limit, 10):
            examples.append(
                dict(
                    **info,
                    complete=enough,
                    after=after,
                    distance_mg_dl=distance if target else None,
                    curve=[
                        {"minute": rounded((x.at - r.at) / MIN), "value": x.value}
                        for x in [r, *rows]
                    ],
                )
            )
    return {
        "matched": len(matches),
        "complete": len(complete),
        "followup_coverage_min_pct": 70,
        "incomplete": len(matches) - len(complete),
        "criteria": o.model_dump(exclude_none=True),
        "reference": attributes(w, target) if target else None,
        "with_low": lows,
        "with_high": highs,
        "median_after": {
            str(h): rounded(median(v))
            if (v := [x[str(h)] for x in complete if x[str(h)] is not None])
            else None
            for h in range(1, o.follow_hours + 1)
        },
        "examples": examples,
    }


def detect(w):
    by_hour = defaultdict(list)
    slots = defaultdict(int)
    observed = defaultdict(set)
    meal_days = defaultdict(set)
    weekdays = defaultdict(list)
    hits = defaultdict(dict)
    for t in w.slots:
        local = w.local(t)
        slots[(local.date(), local.hour)] += 1
    for row in w.selected:
        local = w.local(row.at)
        by_hour[(local.date(), local.hour)].append(row)
    for (day, h), rows in by_hour.items():
        coverage = stats(rows, slots[day, h], w.o, origin=w.a)["coverage_pct"]
        if not coverage or coverage < w.o.min_coverage_pct:
            continue
        observed[h].add(day)
        weekdays[day.isoweekday()].extend(rows)
        for r in rows:
            if kind := classify(r, w.o):
                hits[kind, h].setdefault(day, utc(r.at))
    for row in w.bolus:
        local = w.local(row.at)
        day, h = local.date(), local.hour
        if day not in observed[h]:
            continue
        if automatic(row):
            hits["automatic_bolus", h].setdefault(day, utc(row.at))
        if row.data["carb_grams"]:
            after = w.numeric.between(
                row.at + MIN.resolution, row.at + 3 * HOUR + MIN.resolution
            )
            occupied = len({(r.at - row.at - MIN.resolution) // STEP for r in after})
            if not occupied or occupied * 100 < w.o.min_coverage_pct * 36:
                continue
            meal_days[h].add(day)
            if any(r.value > w.o.high for r in after):
                hits["high_after_carb_bolus", h].setdefault(day, utc(row.at))
    found = []
    for (kind, h), dates in hits.items():
        if len(dates) >= w.o.min_days:
            eligible = meal_days[h] if kind == "high_after_carb_bolus" else observed[h]
            found.append(
                {
                    "kind": kind,
                    "hour": h,
                    "days": len(dates),
                    "observed_days": len(eligible),
                    "frequency_pct": pct(len(dates), len(eligible)),
                    "examples": list(dates.values())[:5],
                }
            )
    found.sort(key=lambda r: (-r["days"], r["hour"], r["kind"]))
    by_day = []
    for day, rows in sorted(weekdays.items()):
        by_day.append(
            {
                "weekday": day,
                "dates": len({w.local(r.at).date() for r in rows}),
                "metrics": stats(
                    rows,
                    sum(
                        n
                        for (d, h), n in slots.items()
                        if d.isoweekday() == day and d in observed[h]
                    ),
                    w.o,
                    origin=w.a,
                ),
            }
        )

    def group(weekend):
        rows = [r for r in w.selected if (w.local(r.at).weekday() >= 5) == weekend]
        n = sum((w.local(t).weekday() >= 5) == weekend for t in w.slots)
        return stats(rows, n, w.o, origin=w.a)

    return {
        "count": len(found),
        "patterns": found[: w.o.limit],
        "by_weekday": by_day,
        "weekday": group(False),
        "weekend": group(True),
        "mean_observed_days_per_hour": mean(len(observed[h]) for h in range(24)),
    }


TOOLS = {
    "find_similar_situations": (
        Similar,
        similar,
        "Un antecedente por día. Criterios o reference_at y seguimiento de hasta 6 h",
        "One match per day. Use filters or reference_at and follow up to 6 h",
    ),
    "detect_recurring_patterns": (
        Pattern,
        detect,
        "Franjas recurrentes por días distintos con cobertura",
        "Repeated time bands by distinct days with coverage",
    ),
}
