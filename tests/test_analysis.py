import json
from datetime import UTC, datetime, timedelta

import pytest

from tandem_mcp import store
from tandem_mcp.analysis import run
from tandem_mcp.dates import Invalid, utc
from tandem_mcp.source_csv import import_csv

START = datetime(2026, 1, 1, tzinfo=UTC)


def at(minutes):
    return utc(START + timedelta(minutes=minutes))


def history(tmp_path, samples, *extra):
    db = tmp_path / "test.db"
    data = "Serial Number,Timestamp,CGM Glucose Value (mg/dL)\n" + "".join(
        f"PRIVATE,{at(i * 5)},{x}\n" for i, x in enumerate(samples) if x is not None
    )
    import_csv([data.encode(), *extra], db, "UTC")
    return db


def call(path, name, end=1440, start=0, **options):
    with store.reader(path) as con:
        result = run(con, name, at(start), at(end), {"tz": "UTC", **options})
        assert "PRIVATE" not in json.dumps(result, allow_nan=False)
        return result


def test_metrics(tmp_path):
    db = history(tmp_path, [60, 70, 180, 190, None, "LO", ">400"])
    r = call(db, "get_glucose_metrics", 35)
    m = r["metrics"]
    assert (m["tbr_pct"], m["tir_pct"], m["tar_pct"]) == (25, 50, 25)
    assert m["mean"] == 125 and m["numeric"] == 4 and m["non_numeric"] == 2
    assert m["coverage_pct"] == 57.14 and m["gmi_pct"] is None
    assert r["hourly"][0]["p50"] == 125
    assert r["last_import_at"] and r["latest_measurement_at"] == at(30)
    diff = call(db, "compare_periods", 20, 10)
    assert diff["delta"]["mean"] == 120 and diff["hourly"][0]["delta_tir_pp"] == 0
    assert (
        call(db, "get_glucose_metrics", 20, weekdays=[1])["metrics"]["tir_pct"] is None
    )


def test_long(tmp_path):
    db = history(tmp_path, [100] * 4032)
    result = call(db, "get_glucose_metrics", 14 * 1440)
    assert result["metrics"]["gmi_pct"] == 5.7
    assert len(json.dumps(result)) < 20000
    assert (
        call(db, "get_glucose_metrics", 366 * 1440)["metrics"]["expected"] == 366 * 288
    )
    for end, opts in [
        (367 * 1440, {}),
        (0, {}),
        (15, {"tz": "bad"}),
        (15, {"low": 200}),
        (10, {"ref_start": at(0)}),
    ]:
        with pytest.raises(Invalid):
            call(db, "get_glucose_metrics", end, **opts)


def test_episodes(tmp_path):
    db = history(tmp_path, [100, 60, 55, 80, None, 65, None, 60, 210, 220])
    rows = call(db, "find_glucose_episodes")["episodes"]
    assert len(rows) == 4 and rows[-1]["kind"] == "high"
    assert rows[0]["extreme"] == 55 and rows[0]["observed_minutes"] == 5
    assert rows[0]["recovery_at"] == at(15)
    assert rows[1]["recovery_at"] is None
    assert call(db, "get_episode_context", 50)["curve"][0]["value"] == 100
    nights = call(db, "analyze_overnight", 1440 * 2, -120)
    assert nights["nights_with_low"] == 1 and nights["nights_with_data"] == 1


def test_therapy(tmp_path):
    db = history(
        tmp_path,
        [100 + i for i in range(60)],
        (
            "Serial Number,Completion Date Time,Insulin Delivered,Bolus Type,Carb Size,Target BG (mg/dL),Carb Ratio,Correction Factor\n"
            f"PRIVATE,{at(5)},2,Meal,30,110,15,50\nPRIVATE,{at(65)},0.4,Automatic,,,,\n"
            f"PRIVATE,{at(125)},0.3,Automatic,,,,\n"
        ).encode(),
        (
            "Serial Number,Event Date,"
            + ",".join(f"{h:02d}" for h in range(24))
            + "\nPRIVATE,2026-01-01,0.5,0.6"
            + "," * 22
        ).encode(),
    )
    meals = call(db, "analyze_meals", 300)
    assert meals["count"] == 1
    meal = meals["meals"][0]
    assert (
        meal["after"]["60"] == 113
        and meal["automatic_count"] == 2
        and meal["rise"] == 48
    )
    assert call(db, "compare_meals", 300)["reference"]["count"] == 0
    assert call(db, "get_post_bolus_response", 300)["count"] == 3
    auto = call(db, "analyze_control_iq", 300)
    assert auto["automatic_units"] == 0.7 and auto["basal_units"] == 1.1
    assert auto["sequences"][0]["count"] == 2
    assert call(db, "get_pump_settings_history")["observations"][0]["carb_ratio"] == 15


def test_context(tmp_path):
    from tandem_mcp.context import import_context

    db = history(tmp_path, [100] * 300)
    path = tmp_path / "records.csv"
    header = "series,at,kind,tag,value\n"
    body = f"PRIVATE,{at(0)},site_change,,\nPRIVATE,{at(1)},capillary,,108\nPRIVATE,{at(7)},diary,sport,\n"
    path.write_text(header + body)
    import_context(path, db)
    assert import_context(path, db)["counts"]["diary"]["repeated"] == 1
    assert call(db, "compare_capillary")["pairs"][0]["difference"] == 8
    assert call(db, "get_diary")["entries"][0]["tag"] == "sport"
    assert (
        call(db, "analyze_site_changes", 2880)["days"][0]["metrics"]["numeric"] == 288
    )
    assert (
        call(db, "get_glucose_metrics", 2880, tag="sport")["metrics"]["numeric"] == 288
    )
    path.write_text(
        header
        + body
        + f"PRIVATE,{at(15)},diary,food,\nPRIVATE,{at(1)},capillary,,180\n"
    )
    with pytest.raises(Invalid):
        import_context(path, db)
    assert call(db, "get_diary")["count"] == 1
    path.write_text(
        "series,at,kind,profile,segment,basal_rate,carb_ratio\n"
        + f"PRIVATE,{at(0)},settings,A,07:00,0.5,15\nPRIVATE,{at(100)},settings,A,07:00,0.5,14\n"
    )
    import_context(path, db)
    assert call(db, "compare_pump_settings")["changes"][0]["field"] == "carb_ratio"
    assert (
        call(db, "compare_before_after_change", 200, change_at=at(100))["delta"]["mean"]
        == 0
    )


def test_patterns(tmp_path):
    db = history(
        tmp_path, [60 if i % 288 == 12 and i < 864 else 120 for i in range(1152)]
    )
    patterns = call(db, "detect_recurring_patterns", 5760)["patterns"]
    assert patterns[0]["days"] == 3 and patterns[0]["observed_days"] == 4
    sims = call(
        db, "find_similar_situations", 5760, hour=1, glucose_min=55, glucose_max=70
    )
    assert sims["matched"] == 3 and sims["complete"] == 3
    assert len(sims["examples"][0]["curve"]) > 1
    report = call(db, "prepare_clinical_review", 5760)
    assert report["patterns"] and report["months"][0]["metrics"]["numeric"] == 1152


def test_confirm_glucose(tmp_path):
    db = history(tmp_path, [100, 110])
    value = "Tipo de dispositivo,Número de serie,Descripción,Fecha y hora del caso,Glucosa (mg/dl),Nota\nTest,PRIVATE,GLUCOSA,2026-01-01T00:02Z,98,SECRET"
    result = import_csv([value.encode()], db, confirm_capillary=True)
    assert result["counts"]["capillary"]["new"] == 1
    data = call(db, "compare_capillary")
    assert "SECRET" not in str(data) and data["pairs"][0]["difference"] == -2
    assert call(db, "compare_capillary", tolerance_minutes=1)["unmatched"] == 1
    with pytest.raises(Invalid):
        import_csv([value.replace(",98,", ",,").encode()], db, confirm_capillary=True)
    with store.reader(db) as con:
        assert store.status(con)["reading_count"] == 2


@pytest.mark.parametrize(
    "line",
    [
        "series,at,kind,tag\nPRIVATE,2026-01-01T00:00Z,diary,not a tag",
        "series,at,kind,profile,segment\nPRIVATE,2026-01-01T00:00Z,settings,A,07:00",
        "series,at,kind,profile,segment\nPRIVATE,2026-01-01T00:00Z,settings,A,25:00",
        "series,at,kind\nPRIVATE,2026-01-01T00:00Z,unsupported",
        "series,at,kind,value\nPRIVATE,2026-01-01T00:00Z,capillary,0",
        "series,at,kind\n,2026-01-01T00:00Z,site_change",
        "series,at,kind\nPRIVATE,2026-01-01T00:00Z,site_change,more",
        "series,at,kind,name\nPRIVATE,2026-01-01T00:00Z,site_change,SECRET",
        "series,at,kind",
    ],
)
def test_bad_context(line, tmp_path):
    from tandem_mcp.context import import_context

    path = tmp_path / "bad.csv"
    path.write_text(line)
    with pytest.raises(Invalid, match="Contexto"):
        import_context(path, tmp_path / "db")
    assert not (tmp_path / "db").exists()


def test_filters_and_limits(tmp_path):
    db = history(
        tmp_path,
        [100] * 580,
        (
            "Serial Number,Completion Date Time,Insulin Delivered,Bolus Type,Carb Size\n"
            + f"PRIVATE,{at(10)},2,Meal,30\nPRIVATE,{at(15)},,Automatic,0"
        ).encode(),
    )
    assert call(db, "analyze_control_iq")["automatic_share_pct"] is None
    assert call(db, "analyze_meals", grams_min=31)["count"] == 0
    assert call(db, "get_post_bolus_response", bolus_at=at(10))["count"] == 1
    match = call(db, "find_similar_situations", 2900, reference_at=at(20))
    # Two subsequent local dates, the second has just 20 minutes of observations.
    assert (match["matched"], match["complete"], match["incomplete"]) == (2, 1, 1)
    assert call(db, "find_similar_situations", 2900, hour=23)["incomplete"] == 1
    assert (
        call(db, "find_similar_situations", 100, automatic_min=1, carbs_min=25)[
            "matched"
        ]
        == 1
    )
    assert call(db, "find_similar_situations", 100, trend="rising")["matched"] == 0
    assert (
        call(db, "get_glucose_metrics", from_hour=22, to_hour=7)["metrics"]["expected"]
        == 108
    )
    assert (
        call(
            db,
            "compare_periods",
            ref_start=at(0),
            ref_end=at(1440),
            ref_weekdays=[4],
            ref_tag="work",
        )["reference"]["numeric"]
        == 0
    )
    assert (
        call(db, "analyze_overnight", night_start=2, night_end=4)["nights_with_data"]
        == 1
    )
    for name, opts in [
        ("find_similar_situations", {"reference_at": at(-300)}),
        ("find_similar_situations", {"bolus_max": 1, "bolus_min": 2}),
        ("compare_periods", {"ref_end": at(0)}),
        ("compare_before_after_change", {"change_at": at(0)}),
        ("analyze_meals", {"grams_min": 2, "grams_max": 1}),
        ("analyze_overnight", {"night_start": 7}),
        ("prepare_clinical_review", {"ref_start": at(0)}),
        ("get_episode_context", {}),
    ]:
        with pytest.raises(Invalid):
            call(db, name, 2900, **opts)


def test_cli_report(tmp_path, monkeypatch, capsys):
    import sys

    from tandem_mcp.cli import main

    path = tmp_path / "context.csv"
    db = history(tmp_path, [110, 90, 60])
    path.write_text(f"series;at;kind;tag\nPRIVATE;{at(0)};diary;school")
    monkeypatch.setattr(
        sys, "argv", ["tandem-mcp", "import-context", str(path), "--db", str(db)]
    )
    assert main() == 0
    out = tmp_path / "review.html"
    args = [
        "tandem-mcp",
        "report",
        str(out),
        "--db",
        str(db),
        "--start",
        at(0),
        "--end",
        at(60),
    ]
    monkeypatch.setattr(sys, "argv", args)
    assert main() == 0
    text = out.read_text(encoding="utf-8")
    assert (
        "PRIVATE" not in text
        and "__PAYLOAD__" not in text
        and "Resumen para consulta" in text
    )
    assert main() == 2 and out.read_text(encoding="utf-8") == text
    args[2] = str(tmp_path / "invalid.zip")
    assert main() == 2 and "PRIVATE" not in capsys.readouterr().err


def test_units_and_dst(tmp_path):
    db = tmp_path / "db"
    import_csv([b"Timestamp,CGM Glucose Value (mmol/L)\n2026-03-29T00:00Z,5.5"], db)
    with store.reader(db) as con:
        r = run(
            con,
            "get_glucose_metrics",
            "2026-03-29T00:00+01:00",
            "2026-03-30T00:00+02:00",
        )
        assert r["metrics"]["expected"] == 276 and r["metrics"]["mean"] == 99
        assert store.latest(con)["reading"]["value"] == 5.5


def test_clipped_and_sparse(tmp_path):
    db = history(tmp_path, [120] * 576)
    nights = call(db, "analyze_overnight", 2880)
    assert nights["clipped_nights_with_data"] == 2
    assert [r["clipped"] for r in nights["nights"]] == [True, False, True]
    assert call(db, "find_similar_situations", 2880, carbs_min=0)["matched"] == 0
    assert (
        call(db, "detect_recurring_patterns", 2880)["by_weekday"][0]["metrics"][
            "coverage_pct"
        ]
        == 100
    )


def test_meal_tags_and_patterns(tmp_path):
    from tandem_mcp.context import import_context

    bol = "Serial Number,Completion Date Time,Insulin Delivered,Bolus Type,Carb Size\n"
    for d in range(3):
        bol += f"PRIVATE,{at(d * 1440 + 5)},2,Meal,30\nPRIVATE,{at(d * 1440 + 65)},0.5,Automatic,0\n"
    db = history(
        tmp_path, [200 if i % 288 == 8 else 100 for i in range(4 * 288)], bol.encode()
    )
    path = tmp_path / "context.csv"
    path.write_text(
        f"series,at,kind,tag\nPRIVATE,{at(5)},diary,pizza\nPRIVATE,{at(1445)},diary,fruit"
    )
    import_context(path, db)
    res = call(
        db,
        "compare_meals",
        5760,
        meal_tag="pizza",
        ref_meal_tag="fruit",
        ref_start=at(0),
        ref_end=at(5760),
    )
    assert res["current"]["count"] == res["reference"]["count"] == 1
    patterns = {
        p["kind"]: p for p in call(db, "detect_recurring_patterns", 5760)["patterns"]
    }
    assert patterns["high_after_carb_bolus"]["observed_days"] == 3
    assert patterns["automatic_bolus"]["days"] == 3
    assert call(db, "prepare_clinical_review", 5760)["meals"]["overlapping"] == 3
    with store.reader(db) as con:
        timeline = store.page(con, at(0), at(100), 10, None, ["diary"])
        assert timeline["events"][0]["source"] == "local_context"


def test_reimport_recovers_settings_without_duplicate(tmp_path):
    db = history(tmp_path, [100])
    first = f"Serial Number,Completion Date Time,Insulin Delivered\nPRIVATE,{at(0)},1"
    second = f"Serial Number,Completion Date Time,Insulin Delivered,Carb Ratio\nPRIVATE,{at(0)},1,10"
    import_csv([first.encode()], db)
    counts = import_csv([second.encode()], db)["counts"]
    assert counts["bolus"]["repeated"] == counts["bolus_settings"]["new"] == 1
    assert call(db, "analyze_control_iq")["bolus_units"] == 1


def test_overlap_and_edges(tmp_path):
    db = history(
        tmp_path,
        [50, 190, 110],
        (
            "Serial Number,Timestamp,End Date Time,Delivered Basal (U),Basal Kind\n"
            f"PRIVATE,{at(0)},{at(60)},0.2,aggregate\nPRIVATE,{at(30)},{at(90)},0.2,aggregate"
        ).encode(),
    )
    with pytest.raises(Invalid, match="solapados"):
        call(db, "analyze_control_iq")
    assert call(db, "analyze_control_iq", 40)["basal_units"] is None
    assert call(db, "find_glucose_episodes", 15)["episodes"][0]["recovery_at"] is None
    a = call(db, "compare_periods", 15, 10, ref_start=at(0), ref_end=at(10))
    assert a["hourly"][0]["contribution_pp"] == 100
