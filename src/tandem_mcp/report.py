"""The CLI and MCP App use the same local, self-contained view."""

import json
from collections import defaultdict
from copy import copy
from importlib.resources import files

from .core import ERROR, HOUR, MIN, Options, Window, compare, instant, profile, stats
from .dates import Invalid
from .episodes import Night, excursions, overnight
from .patterns import Pattern, detect
from .therapy import Automation, Meals, changes, control, meals

UI = "ui://tandem/review.html"


class Review(Options):
    ref_start: str | None = None
    ref_end: str | None = None


def render(data, lang):
    template = files("tandem_mcp").joinpath("review.html").read_text(encoding="utf-8")
    return template.replace("__LANG__", lang).replace(
        "__PAYLOAD__", json.dumps(data, allow_nan=False).replace("<", "\\u003c")
    )


def monthly(w):
    slots = defaultdict(int)
    groups = defaultdict(list)
    for t in w.slots:
        slots[w.local(t).strftime("%Y-%m")] += 1
    for r in w.selected:
        groups[w.local(r.at).strftime("%Y-%m")].append(r)
    return [
        {"month": k, "metrics": stats(groups[k], n, w.o, origin=w.a)}
        for k, n in slots.items()
    ]


def review(w):
    def section(model, fn):
        view = copy(w)
        view.o = model(tz=w.o.tz, low=w.o.low, high=w.o.high, limit=min(w.o.limit, 5))
        return fn(view)

    if bool(w.o.ref_start) != bool(w.o.ref_end):
        raise Invalid(ERROR)
    a, b = (
        (instant(w.o.ref_start), instant(w.o.ref_end))
        if w.o.ref_start
        else (w.a - (w.b - w.a), w.a)
    )
    diff = compare(w, Window(w.db, a, b, w.o))
    night = section(Night, overnight)
    meal = section(Meals, meals)
    auto = section(Automation, control)
    patterns = section(Pattern, detect)
    events = list(excursions(w.glucose, w.o))
    examples = []
    for event in sorted(events, key=lambda e: -e["observed_minutes"])[
        : min(w.o.limit, 5)
    ]:
        t = instant(event["start"])
        curve = w.glucose.between(t - HOUR, t + 2 * HOUR)
        examples.append(
            {
                **event,
                "curve": [
                    {"minute": round((r.at - t) / MIN, 2), "value": r.value}
                    for r in curve
                ],
            }
        )
    questions = [
        (
            "¿Qué franjas conviene revisar con más datos?",
            "Which time bands need more data?",
        ),
        (
            "¿Qué contexto falta para interpretar los episodios?",
            "What context is missing for these episodes?",
        ),
        (
            "¿Qué diferencias entre periodos merecen seguimiento?",
            "Which differences between periods merit follow-up?",
        ),
    ]
    if night["nights_with_low"]:
        count = night["nights_with_low"]
        questions[0] = (
            f"¿Qué tienen en común las {count} noches con lecturas inferiores a {w.o.low:g} mg/dL?",
            f"What do the {count} nights with readings below {w.o.low:g} mg/dL have in common?",
        )
    if meal["overlapping"]:
        count = meal["overlapping"]
        questions[1] = (
            f"¿Cómo interpretar los {count} bolos con hidratos que coinciden con otros bolos en cuatro horas?",
            f"How should we interpret the {count} carb boluses that overlap with other boluses within four hours?",
        )
    if diff["delta"]["tir_pct"] is not None:
        delta = diff["delta"]["tir_pct"]
        questions[2] = (
            f"¿Qué franjas explican la diferencia de {delta:+g} puntos de tiempo en rango respecto a la referencia?",
            f"Which time bands account for the {delta:+g} percentage point difference in time in range?",
        )
    return {
        "metrics": w.metrics(),
        "hourly": profile(w),
        "comparison": diff,
        "months": monthly(w),
        "overnight": night,
        "meals": meal,
        "automation": auto,
        "settings": changes(w),
        "patterns": patterns["patterns"],
        "episode_count": len(events),
        "episodes": examples,
        "questions": [q[w.lang == "en"] for q in questions],
    }


TOOLS = {
    "prepare_clinical_review": (
        Review,
        review,
        "Preparar informe para consulta y visualizar curvas",
        "Prepare a visit report and explore curves",
    )
}
