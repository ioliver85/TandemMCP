import os
import sys

import pytest
from mcp import Client, StdioServerParameters

from tandem_mcp.source_csv import import_csv

pytestmark = pytest.mark.anyio
WINDOW = {"start": "2026-12-11T20:00:00+01:00", "end": "2026-12-11T23:00:00+01:00"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(tmp_path):
    # Keep the SDK's restricted child environment. Forward only test instrumentation.
    env = {k: os.environ[k] for k in ("COVERAGE_PROCESS_CONFIG",) if k in os.environ}
    params = StdioServerParameters(
        env=env,
        command=sys.executable,
        args=["-m", "tandem_mcp.cli", "serve", "--db", str(tmp_path / "private.db")],
    )
    async with Client(params, read_timeout_seconds=15) as session:
        yield session


async def call(client, name, **args):
    result = await client.call_tool(name, args)
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


async def test_history(client, tmp_path):
    file = tmp_path / "private.csv"
    file.write_text("""Timestamp,CGM Glucose Value (mg/dL)
2026-12-11T22:00Z,98
2026-12-11T19:00Z,LOW
2026-12-11T19:05Z,>400
""")
    import_csv([file], tmp_path / "private.db")
    name = "get_glucose_history"
    first = await call(client, name, **WINDOW, limit=1)
    assert first["readings"][0]["status"] == "below_sensor_range"
    assert first["readings"][0]["value"] is None
    assert first["first_measurement_at"].startswith("2026-12-11T19:00")
    second = await call(client, name, **WINDOW, limit=1, cursor=first["next_cursor"])
    assert second["next_cursor"] is None
    assert second["readings"][0]["status"] == "above_sensor_range"
    for extra in [
        {"limit": 0},
        {"limit": 1001},
        {"limit": True},
        {"start": "2026-12-11T20:00"},
        {"start": WINDOW["end"]},
        {"start": "2026-10-01T00:00Z"},
        {"cursor": "bad"},
        {"cursor": first["next_cursor"]},
    ]:
        assert (await client.call_tool(name, WINDOW | extra)).is_error


async def test_timeline(client, tmp_path):
    from pathlib import Path

    db = tmp_path / "private.db"
    file = Path(__file__).parent / "fixtures/tandem-synthetic.csv"
    import_csv([file], db, "Europe/Madrid")
    name = "get_therapy_timeline"
    result = await call(client, name, **WINDOW)
    assert "TEST-009" not in str(result) and "private.db" not in str(result)
    events = result["events"]
    assert [e["type"] for e in events] == [
        "glucose",
        "basal",
        "bolus",
        "carbs",
        "bolus",
        "glucose",
    ]
    assert events[1]["data"]["measures"][0] == {
        "value": 0.63,
        "unit": "U/h",
        "meaning": "scheduled",
    }
    cursor = None
    for expected in [events[2], events[4]]:
        page = await call(
            client, name, **WINDOW, limit=1, types=["bolus"], cursor=cursor
        )
        assert page["events"] == [expected]
        cursor = page["next_cursor"]
    assert cursor is None
    assert events[2]["data"]["requested_units"] == 2.4
    assert events[2]["data"]["delivered_units"] == 1.8
    assert events[4]["data"]["delivered_units"] is None
    agg = tmp_path / "agg.csv"
    agg.write_text(
        "Serial Number,Event Date,"
        + ",".join(f"{h:02d}" for h in range(24))
        + "\nTEST-009,2026-12-11,"
        + ",".join(["0.5"] * 24)
    )
    import_csv([agg], db, "Europe/Madrid")
    overlap = await call(
        client,
        name,
        start="2026-12-11T19:30Z",
        end="2026-12-11T20:00Z",
        types=["basal"],
    )
    (entry,) = overlap["events"]
    assert entry["occurred_at"].startswith("2026-12-11T19:00")
    assert entry["data"]["end_at"].startswith("2026-12-11T20:00")
    assert entry["data"]["kind"] == "aggregate"
    assert (await client.call_tool(name, WINDOW | {"types": ["unknown"]})).is_error


async def test_status(client, tmp_path):
    tools = (await client.list_tools()).tools
    from tandem_mcp.analysis import TOOLS

    assert {t.name for t in tools} == set(TOOLS) | {
        "get_latest_glucose",
        "get_glucose_history",
        "get_therapy_timeline",
        "get_source_status",
    }
    assert all(t.annotations.read_only_hint and t.output_schema for t in tools)
    status = await call(client, "get_source_status")
    assert status["reading_count"] == 0 and status["last_import_at"] is None
    assert status["data_types"]["sleep"]["status"] == "not_imported"
    assert status["data_types"]["glucose"]["status"] == "not_imported"
    assert await call(client, "get_latest_glucose") == {
        "reading": None,
        "last_import_at": None,
    }
    db = tmp_path / "private.db"
    assert not db.exists()
    file = tmp_path / "private.csv"
    file.write_text(
        "Timestamp,CGM Glucose Value (mg/dL),Name,Serial Number\n2026-10-25T02:05:00+02:00,114,Ana,000094"
    )
    summary = import_csv([file], db)
    latest = await call(client, "get_latest_glucose")
    assert latest["reading"]["measured_at"].startswith("2026-10-25T00:05")
    assert latest["last_import_at"] == summary["last_import_at"]
    status = await call(client, "get_source_status")
    assert (
        status["reading_count"] == 1
        and status["latest_measurement_at"] == latest["reading"]["measured_at"]
    )
    empty = await call(
        client, "get_therapy_timeline", **WINDOW, types=["glucose", "bolus", "sleep"]
    )
    assert empty["events"] == []
    assert [
        empty["data_types"][t]["status"] for t in ("glucose", "bolus", "sleep")
    ] == ["imported", "not_imported", "not_imported"]
    for private in ["Ana", "000094", "private.csv", "private.db"]:
        assert private not in str([latest, status, empty])


async def test_live_import(client, tmp_path):
    file = tmp_path / "data.csv"
    db = tmp_path / "private.db"
    content = "Timestamp,CGM Glucose Value (mg/dL)\n2026-12-11T19:00Z,101\n2026-12-11T19:10Z,106\n"
    file.write_text(content)
    import_csv([file], db)
    name = "get_glucose_history"
    args = dict(**WINDOW, limit=1)
    first = await call(client, name, **args)
    args["cursor"] = first["next_cursor"]
    import_csv([file], db)
    assert (await call(client, name, **args))["readings"][0]["value"] == 106
    file.write_text(content + "2026-12-11T19:05Z,104\n")
    import_csv([file], db)
    assert (await client.call_tool(name, args)).is_error
    assert [r["value"] for r in (await call(client, name, **WINDOW))["readings"]] == [
        101,
        104,
        106,
    ]


async def test_error_privacy(client, tmp_path):
    result = await client.call_tool(
        "get_glucose_history", WINDOW | {"limit": "PRIVATE_NAME"}
    )
    assert result.is_error and "PRIVATE_NAME" not in str(result.content)
    (tmp_path / "private.db").write_text("BROKEN_DB")
    result = await client.call_tool("get_source_status", {})
    assert (
        result.is_error
        and "private.db" not in str(result.content)
        and "BROKEN_DB" not in str(result.content)
    )


async def test_watch_while_mcp_running(client, tmp_path):
    import asyncio
    import json
    from pathlib import Path
    from zipfile import ZipFile

    folder = tmp_path / "downloads"
    folder.mkdir()
    cmd = [
        sys.executable,
        "-m",
        "tandem_mcp.cli",
        "watch",
        str(folder),
        "--db",
        str(tmp_path / "private.db"),
        "--interval",
        "1",
        "--settle",
        "1",
        "--tz",
        "Europe/Madrid",
    ]
    assert (await call(client, "get_source_status"))["last_import_at"] is None
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:

        async def message():
            raw = await asyncio.wait_for(proc.stdout.readline(), timeout=12)
            assert raw and b"PRIVATE" not in raw
            return json.loads(raw)

        assert (await message())["status"] == "watching"
        path = folder / "PRIVATE.zip"
        with ZipFile(path, "w") as archive:
            archive.write(
                Path(__file__).parent / "fixtures/tandem-synthetic.csv",
                "nested/PRIVATE.csv",
            )
        assert (await message())["status"] == "imported"
        data = await call(client, "get_therapy_timeline", **WINDOW)
        assert len(data["events"]) == 6 and "PRIVATE" not in str(data)
        before = await call(client, "get_source_status")
        (folder / "second.csv").write_bytes(
            b"Serial Number,Timestamp,CGM Glucose Value (mg/dL)\nTEST-009,2026-12-11T19:20Z,101"
        )
        assert (await message())["status"] == "imported"
        assert (await call(client, "get_latest_glucose"))["reading"]["value"] == 101
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()
    again = await asyncio.create_subprocess_exec(
        *cmd, "--once", stdout=asyncio.subprocess.PIPE
    )
    out, _ = await asyncio.wait_for(again.communicate(), timeout=12)
    assert again.returncode == 0
    assert [json.loads(line)["status"] for line in out.splitlines()] == [
        "duplicate",
        "duplicate",
    ]
    assert (await call(client, "get_source_status"))["reading_count"] == before[
        "reading_count"
    ] + 1


async def test_review_and_ui(client, tmp_path):
    from tandem_mcp.report import UI

    db = tmp_path / "private.db"
    import_csv([b"Timestamp,CGM Glucose Value (mg/dL)\n2026-12-11T19:00Z,101\n"], db)
    tools = {t.name: t for t in (await client.list_tools()).tools}
    assert tools["prepare_clinical_review"].meta["ui"]["resourceUri"] == UI
    page = (await client.read_resource(UI)).contents[0]
    assert (
        page.mime_type == "text/html;profile=mcp-app" and "ui/initialize" in page.text
    )
    for name in tools:
        if name in {
            "get_latest_glucose",
            "get_source_status",
            "get_therapy_timeline",
            "get_glucose_history",
        }:
            continue
        data = await call(client, name, **WINDOW, options={"tz": "UTC", "low": 105})
        assert (
            data["range"] == [105, 180]
            and data["last_import_at"]
            and data["tz"] == "UTC"
        )
        if name == "prepare_clinical_review":
            assert (
                data["metrics"]["tbr_pct"] == 100
                and data["episodes"][0]["extreme"] == 101
            )
    for opts in ({"tz": "PRIVATE"}, {"low": 400}, {"nope": "PRIVATE"}):
        result = await client.call_tool(
            "get_glucose_metrics", WINDOW | {"options": opts}
        )
        assert result.is_error and "PRIVATE" not in str(result.content)


async def test_live_diary(client, tmp_path):
    from tandem_mcp.diary import Journal, make

    path = tmp_path / "private.db"
    import_csv(
        [
            b"Timestamp,CGM Glucose Value (mg/dL)\n2026-12-11T19:00Z,101\n2026-12-11T19:05Z,105\n"
        ],
        path,
    )
    diary = Journal(path)
    event = make("sport", "interval", "2026-12-11T18:45Z", "2026-12-11T19:05Z")
    assert (await call(client, "get_diary", **WINDOW))["count"] == 0
    diary.save(event)
    assert (await call(client, "get_diary", **WINDOW))["entries"][0][
        "mode"
    ] == "interval"
    for scope in ("during", "after"):
        response = await call(
            client,
            "get_glucose_metrics",
            **WINDOW,
            options={"tag": "sport", "tag_scope": scope},
        )
        assert response["metrics"]["numeric"] == 1
    diary.save(make("sport", "day", "2026-12-11", opened=True), diary.entries()[0])
    timeline = await call(client, "get_therapy_timeline", **WINDOW, types=["diary"])
    assert timeline["events"][0]["data"]["open_ended"]
    diary.delete(diary.entries()[0])
    assert (await call(client, "get_diary", **WINDOW))["count"] == 0
