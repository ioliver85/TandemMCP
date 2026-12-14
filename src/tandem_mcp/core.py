"""Local analysis over an immutable snapshot. All instant arithmetic uses UTC."""

import json
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from functools import cached_property
from math import ceil
from statistics import fmean, pstdev
from typing import Annotated, Literal, NamedTuple
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from .dates import Invalid, timestamp, utc

MIN = timedelta(minutes=1)
HOUR = 60 * MIN
DAY = 24 * HOUR
STEP = 5 * MIN
ERROR = "Argumentos de consulta inválidos."
Hour = Annotated[int, Field(ge=0, lt=24)]
Tag = Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,32}$")]
Scope = Literal["during", "day", "after", "outside"]


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    tz: str = "Europe/Madrid"
    low: float = Field(default=70, gt=0)
    high: float = Field(default=180, gt=0)
    limit: int = Field(default=20, ge=1, le=100)


class Filter(Options):
    pump_mode: Literal["sleep", "exercise", "suspension"] | None = Field(
        default=None,
        description="Estimated intervals from PDF charts. Gaps do not imply inactive mode.",
    )
    mode_after_hours: int = Field(
        default=0,
        ge=0,
        le=24,
        description="If positive, select hours after each observed end instead of during.",
    )
    weekdays: list[Annotated[int, Field(ge=1, le=7)]] | None = Field(
        default=None, min_length=1, max_length=7
    )
    from_hour: Hour = 0
    to_hour: int = Field(default=24, ge=1, le=24)
    tag: Tag | None = None
    tag_scope: Scope = Field(
        default="during",
        description="during = recorded interval (local day for points), day = whole affected dates, after = after the end, outside = complement of during",
    )
    after_hours: int = Field(default=6, ge=1, le=48)


class Compare(Filter):
    ref_pump_mode: Literal["sleep", "exercise", "suspension"] | None = None
    ref_start: str | None = None
    ref_end: str | None = None
    ref_weekdays: list[Annotated[int, Field(ge=1, le=7)]] | None = Field(
        default=None, min_length=1, max_length=7
    )
    ref_tag: Tag | None = None
    ref_tag_scope: Scope | None = None


class Change(Options):
    change_at: str | None = None


def instant(value):
    return datetime.fromisoformat(timestamp(value, query=True))


def validate(a, b):
    if not a < b <= a + 366 * DAY:
        raise Invalid(ERROR)


class Row(NamedTuple):
    at: datetime
    data: dict

    @property
    def value(self):
        return self.data["value"]

    def public(self):
        return {"at": utc(self.at), **self.data}


class Series(list):
    def index_at(self, at):
        return bisect_left(self, at, key=lambda row: row.at)

    def between(self, a, b):
        return Series(self[self.index_at(a) : self.index_at(b)])

    def nearest(self, at, tolerance=5 * MIN):
        i = self.index_at(at)
        row = min(
            self[max(i - 1, 0) : i + 1], key=lambda r: abs(r.at - at), default=None
        )
        return row if row and abs(row.at - at) <= tolerance else None


def ticks(a, b):
    while a < b:
        yield a
        a += STEP


def rounded(x):
    return round(x, 2) if x is not None else None


def mean(values):
    data = [x for x in values if x is not None]
    return rounded(fmean(data)) if data else None


def pct(n, d):
    return rounded(100 * n / d) if d else None


def difference(a, b):
    return rounded(a - b) if a is not None and b is not None else None


def quantiles(values):
    s = sorted(values)
    result = {}
    for p in (5, 25, 50, 75, 95):
        if not s:
            result[f"p{p}"] = None
            continue
        i = (len(s) - 1) * p / 100
        result[f"p{p}"] = rounded(s[int(i)] + (i - int(i)) * (s[ceil(i)] - s[int(i)]))
    return result


def stats(rows, expected, opt, *, full=False, origin=None):
    numbers = [r for r in rows if r.value is not None]
    v = [r.value for r in numbers]
    n = len(v)
    low = sum(x < opt.low for x in v)
    high = sum(x > opt.high for x in v)
    avg = fmean(v) if n else None
    sd = pstdev(v) if n else None
    occupied = len({(r.at - origin) // STEP for r in numbers}) if origin else n
    coverage = pct(min(expected, occupied), expected)
    return {
        "numeric": n,
        "in_range": n - low - high,
        "non_numeric": len(rows) - n,
        "expected": expected,
        "coverage_pct": coverage,
        "mean": rounded(avg),
        "sd": rounded(sd),
        "cv_pct": pct(sd, avg),
        "tir_pct": pct(n - low - high, n),
        "tbr_pct": pct(low, n),
        "tar_pct": pct(high, n),
        "gmi_pct": rounded(3.31 + 0.02392 * avg)
        if full and expected >= 4032 and occupied >= expected * 0.7 and avg is not None
        else None,
    }


class Window:
    def __init__(self, db, a, b, opt):
        validate(a, b)
        self.db, self.a, self.b, self.o = db, a, b, opt
        self.zone = ZoneInfo(opt.tz)
        self.rows = defaultdict(Series)
        if db:
            for kind, t, payload in db.execute(
                """SELECT kind,at,payload FROM events WHERE at<? AND
                (at>=? OR (kind='diary' AND (until_at>? OR json_extract(payload,'$.open_ended')=1)))
                AND kind IN ('glucose','bolus','basal','settings','bolus_settings','diary','site_change','capillary','pump_config','pdf_summary')
                ORDER BY at,id""",
                (utc(b), utc(a), utc(a)),
            ):
                data = json.loads(payload)
                if (
                    kind == "glucose"
                    and data["unit"] == "mmol/L"
                    and data["value"] is not None
                ):
                    data["value"] = round(data["value"] * 18, 6)
                    data["unit"] = "mg/dL"
                if kind == "basal" and data["kind"] != "aggregate":
                    continue
                self.rows[kind].append(Row(datetime.fromisoformat(t), data))

    def local(self, t):
        return t.astimezone(self.zone)

    @property
    def glucose(self):
        return self.rows["glucose"]

    @cached_property
    def numeric(self):
        return Series(r for r in self.glucose if r.value is not None)

    @property
    def bolus(self):
        return self.rows["bolus"]

    @cached_property
    def tagged(self):
        """Union across entries, including follow-up that starts before this query."""
        spans = []
        if self.db:
            for at, payload in self.db.execute(
                "SELECT at,payload FROM events WHERE kind='diary' ORDER BY at"
            ):
                data = json.loads(payload)
                if data["tag"] != self.o.tag:
                    continue
                start = datetime.fromisoformat(at)
                end = (
                    datetime.fromisoformat(data["end_at"])
                    if data.get("end_at")
                    else None
                )
                if getattr(self.o, "min_duration_minutes", 0) and (
                    not end or end - start < self.o.min_duration_minutes * MIN
                ):
                    continue
                point = not end and not data.get("open_ended")
                scope = getattr(self.o, "tag_scope", "day")
                if scope == "after":
                    if data.get("open_ended"):
                        continue
                    start = end or start
                    end = start + self.o.after_hours * HOUR
                elif point or scope == "day":
                    last = start if point else (end or self.b) - MIN.resolution
                    start = (
                        self.local(start)
                        .replace(hour=0, minute=0, second=0, microsecond=0, fold=0)
                        .astimezone(self.a.tzinfo)
                    )
                    end = (
                        self.local(last).replace(
                            hour=0, minute=0, second=0, microsecond=0, fold=0
                        )
                        + DAY
                    ).astimezone(self.a.tzinfo)
                spans.append((start, end or self.b))
        merged = []
        for start, end in sorted(spans):
            if start >= end:
                continue
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        return merged

    @cached_property
    def mode_spans(self):
        merged = []
        if self.db:
            for start, end in self.db.execute(
                "SELECT at,until_at FROM events WHERE kind=? AND until_at IS NOT NULL ORDER BY at",
                (self.o.pump_mode,),
            ):
                a, b = instant(start), instant(end)
                if merged and a <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
                else:
                    merged.append((a, b))
        if self.o.mode_after_hours:
            # A chart cut at local midnight alone does not establish a mode exit.
            return [
                (b, b + self.o.mode_after_hours * HOUR)
                for _, b in merged
                if self.local(b).time() != datetime.min.time()
            ]
        return merged

    def covers_tag(self, t, end=None):
        if getattr(self.o, "pump_mode", None):
            j = bisect_right(self.mode_spans, t, key=lambda pair: pair[0])
            if (
                not j
                or t >= self.mode_spans[j - 1][1]
                or end
                and end > self.mode_spans[j - 1][1]
            ):
                return False
        if not getattr(self.o, "tag", None):
            return True
        i = bisect_right(self.tagged, t, key=lambda pair: pair[0])
        if getattr(self.o, "tag_scope", None) == "outside":
            return (not i or t >= self.tagged[i - 1][1]) and (
                not end or i == len(self.tagged) or end <= self.tagged[i][0]
            )
        return bool(
            i
            and t < self.tagged[i - 1][1]
            and (not end or end <= self.tagged[i - 1][1])
        )

    def includes(self, t):
        if not isinstance(self.o, Filter):
            return True
        local = self.local(t)
        o = self.o
        in_hours = (
            o.from_hour <= local.hour < o.to_hour
            if o.from_hour < o.to_hour
            else local.hour >= o.from_hour or local.hour < o.to_hour
        )
        return (
            in_hours
            and (not o.weekdays or local.isoweekday() in o.weekdays)
            and self.covers_tag(t)
        )

    @cached_property
    def selected(self):
        return Series(r for r in self.glucose if self.includes(r.at))

    @cached_property
    def slots(self):
        return [t for t in ticks(self.a, self.b) if self.includes(t)]

    def period(self):
        return {"start": utc(self.a), "end": utc(self.b)}

    def metrics(self):
        return stats(
            self.selected,
            len(self.slots),
            self.o,
            origin=self.a,
            full=len(self.slots) == ceil((self.b - self.a) / STEP)
            and self.b - self.a >= 14 * DAY,
        )

    def reference(self):
        o = self.o
        if bool(o.ref_start) != bool(o.ref_end):
            raise Invalid(ERROR)
        a, b = (
            (instant(o.ref_start), instant(o.ref_end))
            if o.ref_start
            else (self.a - (self.b - self.a), self.a)
        )
        changes = {}
        if o.ref_pump_mode:
            changes["pump_mode"] = o.ref_pump_mode
        if o.ref_weekdays:
            changes["weekdays"] = o.ref_weekdays
        if o.ref_tag:
            changes["tag"] = o.ref_tag
        if o.ref_tag_scope:
            changes["tag_scope"] = o.ref_tag_scope
        return Window(self.db, a, b, o.model_copy(update=changes))


def profile(w):
    groups = defaultdict(list)
    expected = defaultdict(int)
    for t in w.slots:
        expected[w.local(t).hour] += 1
    for r in w.selected:
        groups[w.local(r.at).hour].append(r)
    return [
        {
            "hour": h,
            **stats(groups[h], expected[h], w.o, origin=w.a),
            **quantiles(r.value for r in groups[h] if r.value is not None),
        }
        for h in range(24)
    ]


def metrics(w):
    return {"metrics": w.metrics(), "hourly": profile(w)}


def compare(w, ref=None):
    ref = ref or w.reference()
    a, b = w.metrics(), ref.metrics()
    hourly = [
        {
            "hour": x["hour"],
            "delta_tir_pp": difference(x["tir_pct"], y["tir_pct"]),
            "current": x["tir_pct"],
            "reference": y["tir_pct"],
            "counts": [x["numeric"], y["numeric"]],
            # Each hourly count uses its full period's denominator.
            "contribution_pp": rounded(
                100 * (x["in_range"] / a["numeric"] - y["in_range"] / b["numeric"])
            )
            if a["numeric"] and b["numeric"]
            else None,
        }
        for x, y in zip(profile(w), profile(ref))
    ]
    return {
        "current": w.period() | a,
        "reference": ref.period() | b,
        "delta": {k: difference(a[k], b[k]) for k in a},
        "hourly": hourly,
    }


def before_after(w):
    if w.o.change_at:
        pivot = instant(w.o.change_at)
    else:
        pivot = w.a + (w.b - w.a) / 2
    if not w.a < pivot < w.b:
        raise Invalid(ERROR)
    return compare(Window(w.db, pivot, w.b, w.o), Window(w.db, w.a, pivot, w.o))
