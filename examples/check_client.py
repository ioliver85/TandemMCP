"""Run the installed CLI and official MCP client against an isolated synthetic history."""

import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import Client, StdioServerParameters


async def main():
    command = shutil.which("tandem-mcp")
    if not command:
        raise RuntimeError(
            "Ejecuta con uv run --locked python examples/check_client.py"
        )
    csv = Path(__file__).resolve().parents[1] / "tests/fixtures/tandem-synthetic.csv"
    with TemporaryDirectory() as folder:
        db = str(Path(folder) / "synthetic.sqlite3")
        for _ in range(2):
            await asyncio.to_thread(
                subprocess.run,
                [command, "import-csv", str(csv), "--tz", "Europe/Madrid", "--db", db],
                check=True,
            )
        async with Client(
            StdioServerParameters(command=command, args=["serve", "--db", db])
        ) as client:
            tools = await client.list_tools()
            print(", ".join(tool.name for tool in tools.tools))
            window = {
                "start": "2026-12-11T20:00:00+01:00",
                "end": "2026-12-11T23:00:00+01:00",
            }
            for name, args in [
                ("get_source_status", {}),
                ("get_latest_glucose", {}),
                ("get_glucose_history", window),
                (
                    "get_therapy_timeline",
                    window | {"types": ["glucose", "basal", "bolus"]},
                ),
            ]:
                result = await client.call_tool(name, args)
                if result.is_error or result.structured_content is None:
                    raise RuntimeError(name)
                data = result.structured_content
                if name == "get_therapy_timeline":
                    assert [e["type"] for e in data["events"]] == [
                        "glucose",
                        "basal",
                        "bolus",
                        "bolus",
                        "glucose",
                    ]
                    print(json.dumps(data["events"], indent=2))
                if name == "get_source_status":
                    assert data["reading_count"] == 2
                if name == "get_latest_glucose":
                    assert data["reading"]["value"] == 118
                if name == "get_glucose_history":
                    assert len(data["readings"]) == 2


if __name__ == "__main__":
    asyncio.run(main())
