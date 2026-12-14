import json
import os
import sys

import pytest
from mcp import Client, StdioServerParameters

from tandem_mcp import store
from tandem_mcp.cli import main
from tandem_mcp.diary import Journal, make
from tandem_mcp.server import build
from tandem_mcp.source_csv import import_csv

ADD, EDIT, CLOSE, DELETE = (
    f"{verb}_diary_event" for verb in ("add", "update", "close", "delete")
)
WINDOW = {"start": "2026-01-01T00:00+01:00", "end": "2026-01-05T00:00+01:00"}
OPEN = {"mode": "day", "start": "2026-01-01", "tag": "enfermo", "open_ended": True}
BOLUS = "2026-01-01T13:02:25Z"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "synthetic.db"
    import_csv(
        [
            b"Timestamp,CGM Glucose Value (mg/dL)\n2026-01-01T13:00Z,100\n",
            f"Completion Date Time,Insulin Delivered,Carb Size\n{BOLUS},1,40\n".encode(),
        ],
        path,
    )
    return path


async def ok(client, tool, **args):
    result = await client.call_tool(tool, args)
    assert not result.is_error, result.content
    return result.structured_content


async def fail(client, tool, **args):
    result = await client.call_tool(tool, args)
    assert result.is_error and "PRIVATE" not in str(result.content), result.content


def config(db, monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["tandem-mcp", "config", "--db", str(db), "--allow-diary-writes"]
    )
    assert main() == 0
    return json.loads(capsys.readouterr().out)["mcpServers"]["tandem"]


def source(path):
    with store.reader(path) as con:
        return con.execute(
            "SELECT * FROM events WHERE kind!='diary' ORDER BY id"
        ).fetchall(), store.last_import(con)


@pytest.mark.anyio
async def test_chat_stdio(db, monkeypatch, capsys):
    original = source(db)
    settings = config(db, monkeypatch, capsys)
    assert "--allow-diary-writes" in settings["args"]
    env = {k: os.environ[k] for k in ("COVERAGE_PROCESS_CONFIG",) if k in os.environ}
    async with Client(
        StdioServerParameters(**settings, env=env), read_timeout_seconds=20
    ) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
        assert {k for k, t in tools.items() if not t.annotations.read_only_hint} == {
            ADD,
            EDIT,
            CLOSE,
            DELETE,
        }
        assert tools[DELETE].annotations.destructive_hint
        assert not tools[ADD].annotations.destructive_hint
        result = await ok(c, ADD, **OPEN)
        assert result["status"] == "created"
        first = result["entry"]["event_id"]
        assert (await ok(c, ADD, **OPEN))["status"] == "duplicate"
        assert (await ok(c, "get_diary", **WINDOW))["entries"] == [result["entry"]]
        changed = await ok(c, EDIT, event_id=first, tag="fiebre")
        event_id = changed["entry"]["event_id"]
        assert event_id != first and changed["entry"]["open_ended"]
        await fail(c, CLOSE, event_id=first, end="2026-01-02")
        closed = await ok(c, CLOSE, event_id=event_id, end="2026-01-02")
        assert closed["entry"]["end_at"] == "2026-01-02T23:00:00.000000Z"
        latest = closed["entry"]["event_id"]
        await fail(c, CLOSE, event_id=latest, end="2026-01-03")
        preview = await ok(c, DELETE, event_id=latest)
        assert (
            preview["status"] == "confirmation_required"
            and preview["entry"] == closed["entry"]
        )
        await fail(c, DELETE, event_id=latest, confirmation_token="PRIVATE")
        assert (await ok(c, "get_diary", **WINDOW))["count"] == 1
        preview = await ok(c, DELETE, event_id=latest)
        args = {"event_id": latest, "confirmation_token": preview["confirmation_token"]}
        assert (await ok(c, DELETE, **args))["status"] == "deleted"
        await fail(c, DELETE, **args)
        assert (await ok(c, "get_diary", **WINDOW))["count"] == 0
    assert source(db) == original


@pytest.mark.anyio
async def test_meal_details(db):
    original = source(db)
    meal = {
        "mode": "meal",
        "start": BOLUS,
        "tag": "comida",
        "first_course": "Puré de calabaza",
        "second_course": "Salmón con limón",
        "dessert": "Yogur con limón",
        "notes": "á" * 500,
    }
    async with Client(build(db, allow_diary_writes=True)) as c:
        await fail(c, ADD, **(meal | {"notes": "PRIVATE" + "á" * 494}))
        await fail(c, ADD, **(meal | {"mode": "point"}))
        entry = (await ok(c, ADD, **meal))["entry"]
        assert (await ok(c, ADD, **meal))["status"] == "duplicate"
        assert (await ok(c, "get_diary", **WINDOW))["entries"] == [entry]
        assert entry["notes"] == "á" * 500
        result = await ok(
            c,
            "compare_meals",
            **WINDOW,
            options={
                "food": "LIMÓN",
                "ref_food": "pera",
                "ref_start": WINDOW["start"],
                "ref_end": WINDOW["end"],
            },
        )
        assert result["current"]["count"] == 1 and result["reference"]["count"] == 0
        await fail(c, EDIT, event_id=entry["event_id"], mode="point", start=BOLUS)
        changed = (
            await ok(c, EDIT, event_id=entry["event_id"], dessert="", notes="Sin pera")
        )["entry"]
        assert (
            "dessert" not in changed and changed["first_course"] == meal["first_course"]
        )
        assert (
            changed["at"] == entry["at"]
            and changed["second_course"] == meal["second_course"]
        )
    async with Client(build(db)) as c:
        assert ADD not in {t.name for t in (await c.list_tools()).tools}
        assert (await ok(c, "get_diary", **WINDOW))["entries"][0]["notes"] == "Sin pera"
        assert (await ok(c, "analyze_meals", **WINDOW, options={"food": "pera"}))[
            "count"
        ] == 0
    assert source(db) == original


@pytest.mark.anyio
async def test_meal_and_intervals(db):
    async with Client(build(db, "en", allow_diary_writes=True)) as c:
        meal = {"mode": "meal", "start": BOLUS, "tag": "pasta"}
        await fail(c, ADD, **(meal | {"start": "2026-01-01T13:00Z"}))
        entry = (await ok(c, ADD, **meal))["entry"]
        assert (await ok(c, "analyze_meals", **WINDOW, options={"meal_tag": "pasta"}))[
            "count"
        ] == 1
        day = (await ok(c, ADD, tag="ill", mode="day", start="2026-01-02"))["entry"]
        assert day["end_at"].startswith("2026-01-02T23:00")
        run = (
            await ok(
                c,
                ADD,
                tag="run",
                mode="interval",
                start="2026-01-01T23:45",
                open_ended=True,
            )
        )["entry"]
        await fail(c, CLOSE, event_id=run["event_id"], end="2026-01-01T21:00")
        done = (await ok(c, CLOSE, event_id=run["event_id"], end="2026-01-02T00:15"))[
            "entry"
        ]
        assert done["end_at"].startswith("2026-01-01T23:15")
        revised = (
            await ok(c, EDIT, event_id=done["event_id"], start="2026-01-01T23:30")
        )["entry"]
        assert revised["end_at"] == done["end_at"]
        preview = await ok(c, DELETE, event_id=entry["event_id"])
        await fail(
            c,
            DELETE,
            event_id=day["event_id"],
            confirmation_token=preview["confirmation_token"],
        )
        await fail(c, ADD, **OPEN, delivered_units="PRIVATE")
        await fail(c, ADD, **(OPEN | {"tag": "PRIVATE!"}))
        await fail(c, ADD, **(OPEN | {"open_ended": "true"}))
        await fail(c, EDIT, event_id="PRIVATE", tag="hi")
        assert (await ok(c, "get_diary", **WINDOW))["count"] == 3


@pytest.mark.anyio
async def test_other_client_and_stale_edits(db):
    async with Client(build(db, allow_diary_writes=True)) as c:
        entry = (await ok(c, ADD, **OPEN))["entry"]
        preview = await ok(c, DELETE, event_id=entry["event_id"])
        journal = Journal(db)
        journal.save(make("sport", "point", BOLUS), journal.entries()[0])
        await fail(
            c,
            DELETE,
            event_id=entry["event_id"],
            confirmation_token=preview["confirmation_token"],
        )
        await fail(c, EDIT, event_id=entry["event_id"], tag="old")
    async with Client(build(db)) as c:
        await fail(c, ADD, **OPEN)
        new = (await ok(c, "get_diary", **WINDOW))["entries"][0]
        assert new["tag"] == "sport" and "event_id" not in new


@pytest.mark.anyio
async def test_missing_history(tmp_path):
    db = tmp_path / "PRIVATE"
    async with Client(build(db, allow_diary_writes=True)) as c:
        await fail(c, ADD, **OPEN)
        assert not db.exists()


@pytest.mark.anyio
async def test_two_clients_and_recreated_entry(db):
    async with (
        Client(build(db, allow_diary_writes=True)) as a,
        Client(build(db, allow_diary_writes=True)) as b,
    ):
        entry = (await ok(a, ADD, **OPEN))["entry"]
        second = (await ok(b, "get_diary", **WINDOW))["entries"][0]
        assert entry == second
        preview = await ok(b, DELETE, event_id=entry["event_id"])
        journal = Journal(db)
        journal.delete(journal.entries()[0])
        replacement = (await ok(a, ADD, **OPEN))["entry"]
        assert replacement["event_id"] != entry["event_id"]
        await fail(
            b,
            DELETE,
            event_id=entry["event_id"],
            confirmation_token=preview["confirmation_token"],
        )
        assert (await ok(a, "get_diary", **WINDOW))["entries"] == [replacement]


@pytest.mark.anyio
async def test_expiry_and_legacy_event(db, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from tandem_mcp import diary_mcp
    from tandem_mcp.context import import_context

    path = tmp_path / "synthetic.csv"
    path.write_text(f"series,at,kind,tag\nXX,{BOLUS},diary,lunch\n")
    legacy = tmp_path / "legacy.db"
    import_csv(
        [b"Timestamp,CGM Glucose Value (mg/dL)\n2026-01-01T13:00Z,100\n"],
        legacy,
        series="XX",
    )
    import_context(path, legacy)
    clock = SimpleNamespace(monotonic=lambda: 0)
    monkeypatch.setattr(diary_mcp, "time", clock)
    async with Client(build(legacy, allow_diary_writes=True)) as c:
        old = (await ok(c, "get_diary", **WINDOW))["entries"][0]["event_id"]
        preview = await ok(c, DELETE, event_id=old)
        clock.monotonic = lambda: 301
        await fail(
            c, DELETE, event_id=old, confirmation_token=preview["confirmation_token"]
        )
        await fail(c, EDIT, event_id=old, mode="day")
        await fail(c, EDIT, event_id=old)
        new = (await ok(c, EDIT, event_id=old, mode="day", start="2026-01-03"))["entry"]
        assert new["end_at"].startswith("2026-01-03T23:00")
        await fail(c, EDIT, event_id=old, tag="late")
    async with Client(build(db, allow_diary_writes=True)) as c:
        await fail(c, EDIT, event_id=old, tag="other")
