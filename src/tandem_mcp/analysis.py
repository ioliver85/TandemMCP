from zoneinfo import ZoneInfoNotFoundError

from pydantic import ValidationError

from . import context, episodes, patterns, report, store, therapy
from .core import (
    ERROR,
    Change,
    Compare,
    Filter,
    Window,
    before_after,
    compare,
    instant,
    metrics,
)
from .dates import Invalid

TOOLS = {
    **episodes.TOOLS,
    **therapy.TOOLS,
    **context.TOOLS,
    **patterns.TOOLS,
    **report.TOOLS,
    "get_glucose_metrics": (
        Filter,
        metrics,
        "Métricas, cobertura y percentiles por hora",
        "Metrics, coverage and hourly percentiles",
    ),
    "compare_periods": (
        Compare,
        compare,
        "Comparar periodos y horas",
        "Compare periods and hours",
    ),
    "compare_before_after_change": (
        Change,
        before_after,
        "Comparar antes y después de change_at o punto medio",
        "Compare before and after change_at or midpoint",
    ),
}


def run(db, name, start, end, options=None, lang="es"):
    model, fn, _, _ = TOOLS[name]
    try:
        o = model.model_validate(options or {})
        if getattr(o, "mode_after_hours", 0) and not o.pump_mode:
            raise Invalid(ERROR)
        if o.low >= o.high or isinstance(o, Filter) and o.from_hour == o.to_hour:
            raise Invalid(ERROR)
        w = Window(db, instant(start), instant(end), o)
        w.lang = lang
        result = fn(w)
    except Invalid:
        raise
    except (ValidationError, ValueError, ZoneInfoNotFoundError, OverflowError):
        raise Invalid(ERROR) from None
    latest = store.latest(db)["reading"]
    warnings = []
    if (
        db
        and db.execute(
            "SELECT 1 FROM events WHERE kind='basal_conflict' AND at<? AND until_at>? LIMIT 1",
            (w.period()["end"], w.period()["start"]),
        ).fetchone()
    ):
        warnings.append("basal_conflict_existing_total_retained")
    if getattr(o, "pump_mode", None) or getattr(o, "ref_pump_mode", None):
        warnings.append("estimated_pdf_intervals_incomplete")
    if any(row.value is None for row in w.glucose):
        warnings.append("non_numeric_glucose_excluded")
    if not w.glucose:
        warnings.append("no_cgm_in_window")
    if not w.bolus:
        warnings.append("no_bolus_records_in_window")
    return {
        **w.period(),
        "tz": o.tz,
        "unit": "mg/dL",
        "range": [o.low, o.high],
        "warnings": warnings,
        "last_import_at": store.last_import(db),
        "latest_measurement_at": latest["measured_at"] if latest else None,
        "data_sources": {
            k: v["status"] for k, v in store.availability(db, store.SUPPORTED).items()
        },
        **result,
    }
