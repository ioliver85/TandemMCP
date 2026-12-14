<img src="docs/assets/logo.svg" alt="" width="68" align="left">

# TandemMCP

[![CI](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml)
[![Python 3.12+](docs/assets/python.svg)](pyproject.toml)
[![0.7.0-beta.1](docs/assets/version.svg)](CHANGELOG.md)

**English** · [Español](README.es.md) · [Import guide](docs/import.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

Query glucose and insulin history from Tandem Source exports through a local [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) server. All tools are read-only by default.

> What glucose readings, basal insulin and boluses were recorded yesterday between 20:00 and 23:00 in Madrid? Check every page and show one timeline in local time.

Download a CSV or ZIP from Tandem Source. The importer saves the records in SQLite. Your MCP client starts TandemMCP over **stdio** and can query that history through four history tools and 18 analytical tools. The server requires no portal credentials and opens no network port.

> [!IMPORTANT]
> This independent project is unaffiliated with Tandem Diabetes Care. It uses imported history and the local diary. It provides no live monitoring, pump control or dosing advice. Your AI client may forward results to its provider. Review its privacy settings before connecting personal data.

![Synthetic timeline with a glucose curve, hourly basal totals and two delivered boluses](docs/assets/timeline.en.svg)

[Rebuild this three-hour example](examples/render_demo.py) with `uv run --locked python examples/render_demo.py`. The chart uses an isolated synthetic history. The short installation test below uses a separate five-event timeline.

## Analysis and reports

To [record events in chat](docs/analysis.md#diary-in-chat), generate a configuration with `tandem-mcp config --allow-diary-writes` or add `--allow-diary-writes` to the `serve` arguments of a trusted client. Reconnect the client. Sensor and pump records stay read-only. [AGENTS.md](AGENTS.md) gives Codex project threads instructions in Spanish.

On Windows, open [Diario-TandemMCP.cmd](Diario-TandemMCP.cmd) after importing your history. The Spanish [diary form](docs/analysis.md#diary) supports multi-day illnesses, exercise sessions and meals linked to boluses.

Ask “Which nights had low readings in the last two weeks? Compare with the previous fortnight and show curves and gaps.” Analyze up to 366 days per period, find similar situations, review meals and automatic boluses, or import diary entries and settings. See the [analysis guide](docs/analysis.md) for filters, missing data and upgrades.

Run `uv run --locked python examples/analysis_demo.py` and open `build/demo.html` for an interactive synthetic report with PDF printing. After upgrading, run `uv sync --locked` and restart the MCP client.

## Try it with synthetic data

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), download or clone the repository and open a terminal in its root. The project requires Python 3.12 or later and selects 3.12 by default.

**Windows shortcut.** With uv installed, double-click [Install.cmd](Install.cmd). It installs the locked runtime, tests the four basic tools with synthetic data and prints a local client configuration. No administrator access or Tandem account is required.

**Terminal installation** on Windows, Linux or macOS

```sh
uv sync --locked
uv run --locked python examples/check_client.py --lang en
```

The [example](examples/check_client.py) imports the [sample CSV](tests/fixtures/tandem-synthetic.csv) twice into a temporary database and calls the four basic tools with the official Python MCP client. The second import adds zero records. The filtered timeline contains these five events, shown here in Madrid time.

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
uv run --locked tandem-mcp watch --lang en --tz Europe/Madrid
```

**Upgrading an existing history?** Keep the original time zone. Earlier databases did not record it. The first accepted import requiring a local zone binds the database to that IANA name. Read the [upgrade notes](docs/import.md#time-zones-and-upgrades) before importing.

Use `--once` for one pass. Each ZIP is one transaction. Overlapping reports can add older readings, and conflicting records cause the batch to roll back. See the [import guide](docs/import.md) for individual CSV files, multiple pumps, supported formats and troubleshooting.

**Protect your files.** SQLite stores health data without built-in encryption. The default database is `%USERPROFILE%\AppData\Local\TandemMCP\history.sqlite3` on Windows and `~/TandemMCP/history.sqlite3` elsewhere. Protect the original exports, database and backups.

## Connect an MCP client

For clients supporting local stdio servers, run the following command on your own computer.

```sh
uv run --locked tandem-mcp config --lang en
```

Copy the generated `tandem` entry into the client's `mcpServers` settings. Keep the existing entries. If you imported with `--db`, pass the same option to `config`. The output contains your local path. Keep it private. See [the Windows example](mcp.example.json) for the JSON structure.

Reload the client and ask **“Which data types have been imported, and how recent are they?”** Then try the timeline question above. The client starts the server automatically. Use `--lang en` or `--lang es` with any command. The default is Spanish. Only interface text changes. Source categories and field names stay intact.

| Tool | What it returns |
| --- | --- |
| `get_source_status` | Counts, date ranges and import status by type, plus the last import time. |
| `get_latest_glucose` | Latest stored sensor reading and last import time. |
| `get_glucose_history` | Sensor readings in chronological order with their original units. |
| `get_therapy_timeline` | One timeline filtered by `glucose`, `basal`, `bolus` or `carbs`. Defaults to all four. |

The two raw history queries accept ISO timestamps with an explicit offset, include the start and exclude the end. Each window spans up to **30 days**. Results use UTC. See [query examples and pagination](docs/import.md#query-a-time-window).

## Data coverage

| Export | Evidence |
| --- | --- |
| Spain · five CSV files in a ZIP | Checked locally against an export. Synthetic regression tests cover these headers. |
| English · separate files | Synthetic tests based on public layout references. Other regions still need confirmation. |
| Combined CSV | Experimental synthetic layout only. |

Infusion set changes require local diary entries. Suspensions, Sleep and Exercise modes and alerts lack verified CSV support.

The watcher also reads [combined Spanish PDF reports](docs/import.md#tandem-source-pdf) with profiles, sleep schedules and daily charts. Intervals extracted from images are estimates.

An empty interval can reflect missing records. **Never add hourly basal delivery totals to individual basal doses.** The [format guide](docs/import.md#supported-formats) explains how to interpret each source.

## Development

[Contributing](CONTRIBUTING.md) · [Security and privacy](SECURITY.md) · [MCP contract in Spanish](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Format references](specs/001-tandem-glucose-mcp/research.md)

The project uses the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) and [GitHub Spec Kit](https://github.com/github/spec-kit). The repository includes original code and synthetic fixtures.
