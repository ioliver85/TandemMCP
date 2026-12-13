import json
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

from tandem_mcp.cli import main
from tandem_mcp.server import build


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.parametrize(
    "lang,word", [("en", "Import a batch"), ("es", "Importar un lote")]
)
def test_local_cli(lang, word, capsys, monkeypatch, tmp_path):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["tandem-mcp", "--lang", lang, *args])
        return main()

    with pytest.raises(SystemExit) as exc:
        run("--help")
    assert exc.value.code == 0 and word in capsys.readouterr().out
    run("config", "--db", str(tmp_path / "history.db"))
    server = json.loads(capsys.readouterr().out)["mcpServers"]["tandem"]
    assert Path(server["command"]).is_absolute()
    assert server["args"] == [
        "serve",
        "--lang",
        lang,
        "--db",
        str(tmp_path / "history.db"),
    ]
    assert not (tmp_path / "history.db").exists()
    assert (
        run("import-csv", str(tmp_path / "PRIVATE.csv"), "--db", str(tmp_path / "db"))
        == 2
    )
    error = capsys.readouterr().err
    assert "PRIVATE" not in error
    assert ("File 1, row 1." if lang == "en" else "Archivo 1, fila 1.") in error
    with pytest.raises(SystemExit):
        run("watch", "--interval", "PRIVATE")
    assert "PRIVATE" not in capsys.readouterr().err


@pytest.mark.anyio
@pytest.mark.parametrize(
    "lang,word,error", [("en", "Latest", "offset"), ("es", "Última", "desfase")]
)
@pytest.mark.parametrize("transport", ["stdio", "memory"])
async def test_real_client_language(tmp_path, lang, word, error, transport):
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "tandem_mcp.cli",
            "serve",
            "--lang",
            lang,
            "--db",
            str(tmp_path / "db"),
        ],
    )
    server = params if transport == "stdio" else build(tmp_path / "db", lang)
    async with Client(server, read_timeout_seconds=15) as session:
        tools = {t.name: t for t in (await session.list_tools()).tools}
        from tandem_mcp.analysis import TOOLS

        assert (
            len(tools) == 4 + len(TOOLS)
            and word in tools["get_latest_glucose"].description
        )
        assert all(t.annotations.read_only_hint for t in tools.values())
        for name in tools:
            args = (
                {"start": "2026-01-02T00:00Z", "end": "2026-01-02T01:00Z"}
                if name not in ("get_source_status", "get_latest_glucose")
                else {}
            )
            result = await session.call_tool(name, args)
            assert not result.is_error and result.structured_content
        bad = await session.call_tool(
            "get_glucose_history",
            {"start": "2026-01-01T10:00", "end": "2026-01-02T00:00Z"},
        )
        assert bad.is_error and error in str(bad.content)
        assert str(tmp_path) not in str(bad.content)
