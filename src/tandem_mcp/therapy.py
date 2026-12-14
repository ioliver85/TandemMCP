"""Summary of recorded deliveries. Bolus time need not be ingestion time."""

import itertools
from collections import defaultdict

from pydantic import Field

from .core import (
    ERROR,
    HOUR,
    MIN,
    Compare,
    Filter,
    Options,
    Tag,
    difference,
    instant,
    mean,
    pct,
    rounded,
)
from .dates import Invalid, utc
from .diary import MEAL_FIELDS, MEAL_LIMIT
from .episodes import basal_rows


class Meals(Compare):
    grams_min: float = Field(default=0, ge=0)
    grams_max: float | None = Field(default=None, ge=0)
    bolus_at: str | None = None
    meal_tag: Tag | None = None
    ref_meal_tag: Tag | None = None
    food: str | None = Field(default=None, max_length=MEAL_LIMIT, pattern=r"\S")
    ref_food: str | None = Field(default=None, max_length=MEAL_LIMIT, pattern=r"\S")


class Automation(Filter):
    sequence_minutes: int = Field(default=120, ge=1, le=360)


def automatic(row):
    return any(
        row.data[k]
        in {
            "Automático",
            "Automatic",
            "Auto Correction",
            "Automatic Correction",
            "Control-IQ",
            "AutoBolus",
        }
        for k in ("bolus_type", "delivery_method")
    )


def delivered(rows):
    amounts = [r.data["delivered_units"] for r in rows]
    return round(sum(amounts), 6) if amounts and None not in amounts else None


def response(w, row):
    at = row.at
    stop = at + 4 * HOUR
    prior = w.numeric.between(at - 10 * MIN, at + MIN.resolution)
    baseline = prior[-1].value if prior else None
    curve = w.numeric.between(at, stop + MIN.resolution)
    peak = max(curve, key=lambda r: r.value, default=None)
    others = [x for x in w.bolus.between(at, stop + MIN.resolution) if x is not row]
    after = {}
    for m in (60, 120, 180, 240):
        t = at + m * MIN
        r = curve.nearest(t) if t < w.b else None
        after[str(m)] = r.value if r else None
    return {
        "at": utc(at),
        "time_kind": row.data["time_kind"],
        "grams": row.data["carb_grams"],
        "delivered_units": row.data["delivered_units"],
        "status": row.data["completion_status"],
        "extended_status": row.data["extended_status"],
        "baseline": baseline,
        "baseline_at": utc(prior[-1].at) if prior else None,
        "peak": peak.value if peak else None,
        "rise": difference(peak.value, baseline) if peak else None,
        "peak_minutes": rounded((peak.at - at) / MIN) if peak else None,
        "after": after,
        "numeric_samples": len(curve),
        "window_truncated": stop >= w.b,
        "other_boluses": len(others),
        "automatic_count": sum(map(automatic, others)),
        "other_food_boluses": sum(bool(r.data["carb_grams"]) for r in others),
    }


def meals(w, all_boluses=False):
    o = w.o
    if o.grams_max is not None and o.grams_max < o.grams_min:
        raise Invalid(ERROR)
    selected = instant(o.bolus_at) if o.bolus_at else None
    food = o.food.strip().casefold() if o.food else None
    anchors = {
        r.at
        for r in w.rows["diary"]
        if (not o.meal_tag or r.data["tag"] == o.meal_tag)
        and r.data.get("mode", "point") in ("point", "meal")
        and (
            not food
            or any(
                food in r.data.get(k, "").casefold()
                for k in MEAL_FIELDS
                if k != "notes"
            )
        )
    }
    rows = []
    for r in w.bolus:
        grams = r.data["carb_grams"]
        if (o.meal_tag or food) and r.at not in anchors:
            continue
        if food and not grams:
            continue
        if not w.includes(r.at) or selected and r.at != selected:
            continue
        if not all_boluses and not grams:
            continue
        if (grams or 0) < o.grams_min or (
            o.grams_max is not None and (grams is None or grams > o.grams_max)
        ):
            continue
        rows.append(response(w, r))
    return {
        "count": len(rows),
        "with_baseline": sum(r["baseline"] is not None for r in rows),
        "mean_rise": mean(r["rise"] for r in rows),
        "mean_peak_minutes": mean(r["peak_minutes"] for r in rows),
        "mean_after": {
            str(m): mean(r["after"][str(m)] for r in rows) for m in (60, 120, 180, 240)
        },
        "overlapping": sum(r["other_boluses"] > 0 for r in rows),
        "meals": rows[: o.limit],
    }


def compare_meals(w):
    ref = w.reference()
    if w.o.ref_meal_tag:
        ref.o = ref.o.model_copy(update={"meal_tag": w.o.ref_meal_tag})
    if w.o.ref_food:
        ref.o = ref.o.model_copy(update={"food": w.o.ref_food})
    a, b = meals(w), meals(ref)
    return {
        "current": w.period() | a,
        "reference": ref.period() | b,
        "delta_mean_rise": difference(a["mean_rise"], b["mean_rise"]),
    }


def control(w):
    boluses = [r for r in w.bolus if w.includes(r.at)]
    basal = [
        (t, x)
        for t, x in basal_rows(w, w.a, w.b)
        if w.includes(t)
        and w.includes(instant(x["end_at"]) - MIN.resolution)
        and w.covers_tag(t, instant(x["end_at"]))
    ]

    def summary(bol, base):
        autos = [r for r in bol if automatic(r)]
        return {
            "bolus_count": len(bol),
            "bolus_units": delivered(bol),
            "unknown_deliveries": sum(r.data["delivered_units"] is None for r in bol),
            "automatic_count": len(autos),
            "automatic_units": delivered(autos),
            "basal_intervals": len(base),
            "basal_units": rounded(sum(x["units"] for x in base)) if base else None,
        }

    def grouped(fn):
        groups = defaultdict(lambda: ([], []))
        for r in boluses:
            groups[fn(w.local(r.at))][0].append(r)
        for t, x in basal:
            groups[fn(w.local(t))][1].append(x)
        return [{"key": k, **summary(*groups[k])} for k in sorted(groups)]

    sequences = []
    group = []
    for r in boluses:
        if (
            not automatic(r)
            or group
            and r.at - group[-1].at > w.o.sequence_minutes * MIN
        ):
            group = []
        if automatic(r):
            group.append(r)
            if len(group) == 2:
                sequences.append(group)
    totals = summary(boluses, [x for _, x in basal])
    daily = grouped(lambda t: t.date().isoformat())
    return {
        **totals,
        "automatic_share_pct": pct(
            totals["automatic_units"] or 0, totals["bolus_units"]
        )
        if not totals["unknown_deliveries"]
        else None,
        "hourly": grouped(lambda t: t.hour),
        "days_with_records": len(daily),
        "daily": daily[: w.o.limit],
        "sequence_count": len(sequences),
        "sequences": [
            {
                "start": utc(g[0].at),
                "end": utc(g[-1].at),
                "count": len(g),
                "units": delivered(g),
            }
            for g in sequences[: w.o.limit]
        ],
        "responses": [
            response(w, r)
            for r in itertools.islice(filter(automatic, boluses), w.o.limit)
        ],
    }


def settings(w):
    observations = sorted(
        [
            {"source": kind, **r.public()}
            for kind in ("settings", "bolus_settings")
            for r in w.rows[kind]
        ],
        key=lambda r: r["at"],
    )
    return {
        "count": len(observations),
        "observations": observations[-w.o.limit :],
        "pump_config": [r.public() for r in w.rows["pump_config"][-w.o.limit :]],
        "pdf_summary": [r.public() for r in w.rows["pdf_summary"][-w.o.limit :]],
    }


def changes(w):
    groups = defaultdict(list)
    for r in w.rows["settings"]:
        groups[(r.data["profile"], r.data["segment"])].append(r)
    diffs = []
    for (profile, segment), group in groups.items():
        for old, new in itertools.pairwise(group):
            for field in sorted(old.data.keys() & new.data.keys()):
                if old.data.get(field) != new.data.get(field):
                    diffs.append(
                        {
                            "profile": profile,
                            "segment": segment,
                            "field": field,
                            "before": old.data.get(field),
                            "after": new.data.get(field),
                            "previous_at": utc(old.at),
                            "observed_at": utc(new.at),
                        }
                    )
    diffs.sort(key=lambda x: x["observed_at"])
    return {
        "count": len(diffs),
        "changes": diffs[-w.o.limit :],
        "observations": len(w.rows["settings"]),
    }


TOOLS = {
    "analyze_meals": (
        Meals,
        meals,
        "Bolos con hidratos y evolución a 4 h, sin inferir ingesta",
        "Carb boluses with 4 h response, ingestion time unknown",
    ),
    "compare_meals": (
        Meals,
        compare_meals,
        "Comparar grupos de bolos con hidratos",
        "Compare groups of carbohydrate boluses",
    ),
    "get_post_bolus_response": (
        Meals,
        lambda w: meals(w, True),
        "Respuesta tras bolos, opcional bolus_at",
        "Post-bolus response, optional bolus_at",
    ),
    "analyze_control_iq": (
        Automation,
        control,
        "Bolos automáticos y basal horaria registrada",
        "Automatic boluses and recorded hourly basal",
    ),
    "get_pump_settings_history": (
        Options,
        settings,
        "Ajustes observados y contexto de bolos",
        "Observed settings and bolus context",
    ),
    "compare_pump_settings": (
        Options,
        changes,
        "Diferencias por perfil y tramo observados",
        "Differences by observed profile and segment",
    ),
}
