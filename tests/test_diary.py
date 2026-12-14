from datetime import UTC, datetime, timedelta

import pytest

from tandem_mcp import store
from tandem_mcp.analysis import run
from tandem_mcp.context import import_context
from tandem_mcp.dates import Invalid, utc
from tandem_mcp.diary import Journal, make
from tandem_mcp.source_csv import import_csv


def at(minutes):
    return utc(datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=minutes))


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "history.db"
    cgm = "Timestamp,CGM Glucose Value (mg/dL)\n" + "".join(
        f"{at(i * 5)},100\n" for i in range(288 * 4)
    )
    bol = f"Completion Date Time,Insulin Delivered,Carb Size\n{at(65)},1,10\n{at(120)},2,20"
    basal = (
        "Serial Number,Event Date,"
        + ",".join(f"{i:02}" for i in range(24))
        + "\nXX,2026-01-01,"
        + ",".join(["0.5"] * 24)
    )
    import_csv([v.encode() for v in (cgm, bol, basal)], path, "UTC", "XX")
    return path


def call(db, name="get_glucose_metrics", start=0, end=1440, **options):
    with store.reader(db) as con:
        return run(con, name, at(start), at(end), {"tz": "UTC", **options})


def test_overlap(db):
    j = Journal(db)
    j.save(make("sport", "interval", at(60), at(120)))
    j.save(make("sport", "interval", at(90), at(150)))
    j.save(make("ill", "day", "2026-01-01", "2026-01-03", zone="UTC"))
    assert call(db, tag="sport")["metrics"]["numeric"] == 18
    assert call(db, tag="sport", tag_scope="day")["metrics"]["numeric"] == 288
    assert call(db, tag="sport", tag_scope="outside")["metrics"]["numeric"] == 270
    assert call(db, tag="ill", end=5760)["metrics"]["numeric"] == 864
    assert call(db, "get_diary", 110, 115)["count"] == 3
    assert call(db, "get_diary", 150, 180, tag="sport")["count"] == 0
    assert call(db, "analyze_control_iq", tag="sport")["basal_units"] == 0.5
    assert call(db, "analyze_control_iq", tag="sport")["bolus_units"] == 3
    daily = call(db, "analyze_control_iq", tag="ill")["daily"][0]
    assert daily["bolus_units"] == 3 and daily["basal_units"] == 12
    assert call(db, "get_episode_context", 135, 155)["entries"][0]["tag"] == "ill"
    result = call(
        db,
        "compare_periods",
        tag="sport",
        ref_tag_scope="outside",
        ref_start=at(0),
        ref_end=at(1440),
    )
    assert result["reference"]["numeric"] == 270
    with store.reader(db) as con:
        assert (
            len(store.page(con, at(110), at(115), 10, None, ["diary"])["events"]) == 3
        )


def test_after_and_nights(db):
    j = Journal(db)
    j.save(make("futbol", "interval", at(900), at(960)))
    assert (
        call(db, start=1000, tag="futbol", tag_scope="after")["metrics"]["numeric"]
        == 64
    )
    assert (
        call(db, tag="futbol", tag_scope="after", after_hours=6)["metrics"]["numeric"]
        == 72
    )
    assert call(db, "analyze_overnight", 1320, 3300, tag="futbol")["total_nights"] == 1
    assert (
        call(db, "analyze_overnight", 1320, 3300, tag="futbol", exclude_tag=True)[
            "total_nights"
        ]
        == 1
    )
    assert (
        call(
            db, "analyze_overnight", 1320, 3300, tag="futbol", min_duration_minutes=61
        )["total_nights"]
        == 0
    )


def test_open_and_edit(db):
    j = Journal(db)
    entry = make("ill", "day", "2026-01-01", zone="UTC", opened=True)
    assert j.save(entry) and not j.save(entry)
    assert call(db, "get_diary", 2900, 3000)["entries"][0]["open_ended"]
    assert call(db, tag="ill", tag_scope="after")["metrics"]["numeric"] == 0
    assert call(db, tag="ill", start=2900, end=3000)["metrics"]["numeric"] == 20
    with store.reader(db) as con:
        assert store.page(con, at(2900), at(3000), 10, None, ["diary"])["events"]
    old = j.entries()[0]
    assert j.save(make("ill", "day", "2026-01-01", "2026-01-02", zone="UTC"), old)
    assert call(db, "get_diary", 2880, 3000)["count"] == 0
    with pytest.raises(Invalid):
        j.delete(old)
    j.delete(j.entries()[0])
    assert not j.entries()
    assert call(db, "get_diary")["count"] == 0
    assert call(db)["metrics"]["numeric"] == 288


def test_meal_and_cursor(db):
    j = Journal(db)
    j.save(make("pizza", "meal", at(65)))
    j.save(make("sport", "interval", at(120), at(150)))
    assert call(db, "analyze_meals", meal_tag="pizza")["count"] == 1
    assert call(db, "analyze_meals", meal_tag="sport")["count"] == 0
    with pytest.raises(Invalid):
        j.save(make("pizza", "meal", at(66)))
    with store.reader(db) as con:
        token = store.page(con, at(0), at(1440), 1, None, ["diary"])["next_cursor"]
    sport, pizza = j.entries()
    with pytest.raises(Invalid):
        j.save(make("sport", "interval", at(120), at(150)), pizza)
    j.save(make("pasta", "meal", at(65)), pizza)
    assert call(db, "analyze_meals", meal_tag="pasta")["count"] == 1
    with store.reader(db) as con, pytest.raises(Invalid):
        store.page(con, at(0), at(1440), 1, token, ["diary"])
    j.delete(sport)
    assert call(db, "analyze_meals")["count"] == 2


@pytest.mark.parametrize("date,hours", [("2026-03-29", 23), ("2026-10-25", 25)])
def test_dst(date, hours):
    event = make("ill", "day", date, date)
    assert datetime.fromisoformat(event.data["end_at"]) - datetime.fromisoformat(
        event.at
    ) == timedelta(hours=hours)


def test_csv(db, tmp_path):
    path = tmp_path / "diary.csv"
    path.write_text(
        f"series,at,kind,tag,mode,end_at,open_ended\nXX,{at(1)},diary,old,,,\nXX,{at(30)},diary,run,interval,{at(40)},\nXX,2026-01-02,diary,ill,day,,true"
    )
    import_context(path, db, "UTC")
    assert import_context(path, db, "UTC")["counts"]["diary"]["repeated"] == 3
    assert call(db, tag="old")["metrics"]["numeric"] == 288
    assert call(db, tag="run")["metrics"]["numeric"] == 2
    assert call(db, "get_diary", 1441, 1600)["count"] == 1
    assert not Journal(db).save(make("old", "point", at(1)))


def test_conflicts(db, tmp_path):
    j = Journal(db)
    with pytest.raises(Invalid):
        Journal(tmp_path / "missing.db")
    for args in [
        ("bad tag", "point", at(30)),
        ("ok", "interval", at(4), at(4)),
        ("ok", "day", "2026-02-02", "2026-02-01"),
        ("ok", "interval", at(2)),
        ("ok", "point", at(3), at(5)),
        ("ok", "point", "2026-10-25T02:05"),
    ]:
        with pytest.raises(Invalid):
            make(*args)
    import sqlite3

    with sqlite3.connect(db) as con:
        con.execute("UPDATE meta SET secret=randomblob(32)")
    with pytest.raises(Invalid):
        j.save(make("new", "point", at(30)))
    assert not Journal(db).entries()


def test_form(db, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tandem_mcp.diary_ui import DiaryForm

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        if "display" in str(exc):
            pytest.skip("GUI test requires a display or xvfb-run")
        raise
    root.withdraw()
    try:
        form = DiaryForm(root, db)
        root.update_idletasks()
        monkeypatch.setattr(form, "confirm", lambda text: True)
        form.start.set("01/01/2026")
        form.mode.set("day")
        form.switch()
        form.ongoing.set(True)
        form.visibility()
        form.tag.set("enfermo")
        form.submit()
        assert "guardada" in form.status.get()
        form.tabs.select(form.history_tab)
        root.update()
        form.refresh()

        def select():
            form.tree.selection_set(form.tree.get_children()[0])

        select()
        form.edit(close=True)
        form.end.set("02/01/2026")
        form.submit()
        assert form.journal.entries()[0].data["end_at"] == at(2820)
        form.mode.set("interval")
        form.switch()
        form.start.set("01/01/2026")
        form.end.set("02/01/2026")
        form.begin.set("23:45")
        form.finish.set("00:30")
        form.tag.set("futbol")
        form.submit()
        assert call(db, tag="futbol")["metrics"]["numeric"] == 9
        form.mode.set("meal")
        form.start.set("01/01/2026")
        form.switch()
        form.tag.set("macarrones")
        form.submit()
        assert "Selecciona" in form.status.get()
        form.combo.current(0)
        form.fields["first_course"].insert(
            "1.0", "Macarrones con tomate y queso recién rallado"
        )
        form.fields["dessert"].insert("1.0", "Plátano")
        form.fields["notes"].insert("1.0", "a" * 501)
        form.submit()
        assert "500" in form.status.get()
        form.fields["notes"].delete("1.0", "end")
        form.submit()
        assert not any(form.detail_values().values())
        assert call(db, "analyze_meals", meal_tag="macarrones")["count"] == 1
        form.refresh()
        form.search.set("PLÁTANO")
        select()
        form.edit()
        assert form.combo.current() == 0
        assert form.detail_values()["first_course"].endswith("recién rallado")
        assert form.detail_values()["dessert"] == "Plátano"
        form.tag.set("pasta")
        form.submit()
        assert call(db, "analyze_meals", meal_tag="pasta")["count"] == 1
        assert call(db, "analyze_meals", food="plátano", meal_tag="pasta")["count"] == 1
        form.search.set("futbol")
        form.refresh()
        select()
        form.edit()
        assert form.begin.get() == "23:45" and form.finish.get() == "00:30"
        form.end.set("01/01/2026")
        form.submit()
        assert "posterior" in form.status.get()
        form.reset()
        select()
        monkeypatch.setattr(form, "confirm", lambda text: False)
        form.remove()
        assert len(form.journal.entries()) == 3
        monkeypatch.setattr(form, "confirm", lambda text: True)
        form.remove()
        assert len(form.journal.entries()) == 2
        form.start.set("01/01/2026")
        form.begin.set("16:00")
        form.tag.set("parque")
        form.submit()
        assert call(db, "get_diary", tag="parque")["count"] == 1
    finally:
        root.destroy()
