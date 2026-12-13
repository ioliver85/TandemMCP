# TandemMCP

**English** · [Español](README.es.md) · [Import guide](docs/import.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

Query glucose and insulin history from Tandem Source exports through a local, read-only [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) server.

> What glucose readings, basal insulin and boluses were recorded yesterday between 20:00 and 23:00 in Madrid? Check every page and show one timeline in local time.

Download a CSV or ZIP from Tandem Source. The importer saves the records in SQLite. Your MCP client starts TandemMCP over **stdio** and can query that history through four tools. The server requires no portal credentials and opens no network port.

> [!IMPORTANT]
> This independent project is unaffiliated with Tandem Diabetes Care. It only shows imported history. It provides no live monitoring, pump control or dosing advice. Your AI client may forward results to its provider. Review its privacy settings before connecting personal data.

## Try it with synthetic data

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), download or clone the repository and open a terminal in its root. The project requires Python 3.12 or later and selects 3.12 by default.

```sh
uv sync --locked
uv run --locked python examples/check_client.py
```

The [example](examples/check_client.py) imports the [sample CSV](tests/fixtures/tandem-synthetic.csv) twice into a temporary database and calls all four tools with the official Python MCP client. The second import adds zero records. The filtered timeline contains these five events, shown here in Madrid time.

| Time | Event | Recorded details |
| --- | --- | --- |
| 20:00 | Sensor glucose | 126 mg/dL |
| 20:05 | Scheduled basal | 0.63 U/h |
| 20:05 | Meal bolus, cancelled | 2.4 U requested, 1.8 U delivered |
| 20:05 | Automatic correction | 0.17 U requested, delivery unknown |
| 20:10 | Sensor glucose | 118 mg/dL |

All three events at 20:05 remain distinct. An unknown amount stays `null`, even when the requested amount is known.

## Import your own exports

1. Download a report from **Daily Timeline → Export CSV** in Tandem Source. Keep it outside the repository.
2. Run the command below using the time zone of the report. On Windows, [Iniciar-TandemMCP.cmd](Iniciar-TandemMCP.cmd) starts the watcher with Madrid time and logging enabled.
3. Save the ZIP or CSV in `~/Downloads/TandemMCP`. The watcher creates this folder and checks existing files too. Wait for `imported`. Keep the terminal open for new downloads or stop it with Ctrl+C.

```sh
uv run --locked tandem-mcp watch --tz Europe/Madrid
```

Use `--once` for one pass. Each ZIP is one transaction. Overlapping reports can add older readings, and conflicting records cause the batch to roll back. See the [import guide](docs/import.md) for individual CSV files, multiple pumps, supported formats and troubleshooting.

**Protect your files.** SQLite stores health data without built-in encryption. The default database is `%USERPROFILE%\AppData\Local\TandemMCP\history.sqlite3` on Windows and `~/TandemMCP/history.sqlite3` elsewhere. Protect the original exports, database and backups.

## Connect an MCP client

Choose a client that supports local stdio servers. Merge the `tandem` entry from [mcp.example.json](mcp.example.json) into the client's server configuration. Replace the example path with the absolute path to the executable from your installation.

```json
{
  "mcpServers": {
    "tandem": {
      "command": "D:\\src\\TandemMCP\\.venv\\Scripts\\tandem-mcp.exe",
      "args": ["serve"]
    }
  }
}
```

In PowerShell, run `(Resolve-Path .\.venv\Scripts\tandem-mcp.exe).Path` to find it. On Linux and macOS, use the absolute path to `.venv/bin/tandem-mcp`. If you imported with `--db`, use the same path in `["serve", "--db", "/absolute/path/history.sqlite3"]`.

Reload the client and ask **“Which data types have been imported, and how recent are they?”** Then try the timeline question above. The client starts the server automatically. The CLI messages and tool descriptions are in Spanish.

| Tool | What it returns |
| --- | --- |
| `get_source_status` | Counts, date ranges and import status by type, plus the last import time. |
| `get_latest_glucose` | Latest stored sensor reading and last import time. |
| `get_glucose_history` | Sensor readings in chronological order with their original units. |
| `get_therapy_timeline` | One timeline filtered by `glucose`, `basal`, `bolus` or `carbs`. Defaults to all four. |

Queries accept ISO timestamps with an explicit offset, include the start and exclude the end. Each window spans up to **30 days**. Results use UTC. See [query examples and pagination](docs/import.md#query-a-time-window).

## Data coverage

The Spanish five-file ZIP profile was checked locally. Tests use synthetic data for this profile, English CSV layouts and an experimental combined CSV. Suspensions, Sleep and Exercise modes, alerts and infusion set changes are currently unsupported.

An empty interval can reflect missing records. **Never add hourly basal delivery totals to individual basal doses.** The [format guide](docs/import.md#supported-formats) explains how to interpret each source.

## Development

[Contributing](CONTRIBUTING.md) · [Security and privacy](SECURITY.md) · [MCP contract in Spanish](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Format references](specs/001-tandem-glucose-mcp/research.md)

The project uses the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) and [GitHub Spec Kit](https://github.com/github/spec-kit). The repository includes original code and synthetic fixtures.
