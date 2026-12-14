<img src="docs/assets/logo.svg" alt="" width="68" align="left">

# TandemMCP

[![CI](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ioliver85/TandemMCP/actions/workflows/ci.yml)
[![Python 3.12+](docs/assets/python.svg)](pyproject.toml)
[![0.7.0-beta.1](docs/assets/version.svg)](CHANGELOG.md)

**English** · [Español](README.es.md) · [Import guide](docs/import.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

Query glucose and insulin history from Tandem Source exports through a local [Model Context Protocol](https://github.com/modelcontextprotocol/python-sdk) server. All tools are read-only by default.

> What glucose readings, basal insulin and boluses were recorded yesterday between 20:00 and 23:00 in Madrid? Check every page and show one timeline in local time.

Import a Tandem Source **CSV or ZIP** for readings and insulin history. Add the **Spanish PDF** for pump profiles, schedules and events. Records stay in a local SQLite database. Your MCP client starts the server over **stdio** without portal credentials or network ports.

> [!IMPORTANT]
> This independent project is unaffiliated with Tandem Diabetes Care. It uses imported history and the local diary. It provides no live monitoring, pump control or dosing advice. Your AI client may forward results to its provider. Review its privacy settings before connecting personal data.

![Synthetic timeline with a glucose curve, hourly basal totals and two delivered boluses](docs/assets/timeline.en.svg)

[Rebuild this three-hour example](examples/render_demo.py) with `uv run --locked python examples/render_demo.py`. The chart uses an isolated synthetic history. The short installation test below uses a separate five-event timeline.

## Analysis and reports

Analyze up to **366 days per period** with four history tools and 18 analysis tools. The [analysis guide](docs/analysis.md) covers filters and gaps in the data.

| Example question | Tools and data |
| --- | --- |
| Which nights had low readings? Compare the last two weeks with the previous two. | Use `analyze_overnight` and `compare_periods` with sensor readings. |
| How did glucose change over four hours after boluses for meals with rice versus pasta? | Use `compare_meals` with `food` and `ref_food`. Specify the same period for both groups. |
| How did glucose vary during Exercise mode and in the two hours afterwards? | Run `get_glucose_metrics` twice with `pump_mode="exercise"`. Add `mode_after_hours=2` to the second query. |
| Which pump settings changed between two reports? | Use `get_pump_settings_history` and `compare_pump_settings` to compare observations by profile and time segment. |

### Event diary

On Windows, open [Diario-TandemMCP.cmd](Diario-TandemMCP.cmd) after importing your history. The Spanish form records illnesses, activities and meals. Under **Comida con bolo**, select a bolus with carbohydrates and enter a **first course, second course, dessert and notes**. Each field is optional and accepts up to 500 characters. The short tag stays separate. Search the text and edit entries in [Historial](docs/analysis.md#diary).

Food filters search the three course fields and exclude notes. The analysis uses the bolus timestamp. The actual meal time may differ.

To [record events in chat](docs/analysis.md#diary-in-chat), generate a configuration with `tandem-mcp config --allow-diary-writes` or add `--allow-diary-writes` to the `serve` arguments of a trusted client. Reconnect the client. Sensor and pump records stay read-only. [AGENTS.md](AGENTS.md) gives Codex project threads instructions in Spanish.

MCP clients can read diary text and profile names. Avoid identifying details.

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

1. In Tandem Source, choose **Daily Timeline → Export CSV**. For pump context, also download the original Spanish PDF (mg/dL) with **Resumen general**, **Cronograma diario** and **Configuración de la bomba**. Keep the files outside the repository.
2. Run the command below using the time zone of the report. On Windows, [Iniciar-TandemMCP.cmd](Iniciar-TandemMCP.cmd) starts the watcher with Madrid time and logging enabled.
3. Save CSV, ZIP or PDF files in `~/Downloads/TandemMCP`. The watcher creates the folder and processes each file separately. Check each result for `imported`, `duplicate` or `rejected`. Keep the terminal open for new downloads or stop it with Ctrl+C.

```sh
uv run --locked tandem-mcp watch --lang en --tz Europe/Madrid
```

**Upgrading an existing history?** Keep the original time zone. Earlier databases did not record it. The first accepted import requiring a local zone binds the database to that IANA name. Read the [upgrade notes](docs/import.md#time-zones-and-upgrades) before importing.

Use `--once` for a single pass. By default, a conflict rolls back the batch. If exports disagree on an hourly basal total, `--isolate-hourly` keeps the existing total in calculations and records both values in `basal_conflict`. Analyses covering that interval include a warning. See the [import guide](docs/import.md) before using this option.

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
| `get_therapy_timeline` | Defaults to `glucose`, `basal`, `bolus` and `carbs`. Use `types` to select diary entries, settings and pump events. |

The two raw history queries accept ISO timestamps with an explicit offset, include the start and exclude the end. Each window spans up to **30 days**. Results use UTC. See [query examples and pagination](docs/import.md#query-a-time-window).

## Data coverage

| Export | Evidence |
| --- | --- |
| Spain · five CSV files in a ZIP | Checked locally against an export. Synthetic regression tests cover these headers. |
| English · separate files | Synthetic tests based on public layout references. Other regions still need confirmation. |
| Combined CSV | Experimental synthetic layout only. |
| [Spanish mg/dL PDF](docs/import.md#tandem-source-pdf) | Combined report or settings-only PDF with a pump identifier. Chart recognition depends on the report layout. |

**PDF tables.** `settings` contains profile segments, `pump_config` includes sleep schedules and alert settings, and `pdf_summary` holds period averages. The active profile refers to the upload. Local midnight marks the observation date.

**Daily charts.** Request `sleep`, `exercise`, `suspension`, `profile_change`, `manual_stop` or `maintenance` in the timeline. These are **estimates** and overlapping icons may be missed. Profile changes have no confirmed historical name. Maintenance can mean a cartridge or infusion site event. Record confirmed infusion set changes separately. `alert` captures out-of-range CGM warnings when the printed time matches a unique chart marker.

An empty interval can reflect missing records. **Never add hourly basal delivery totals to individual basal doses.** The [format guide](docs/import.md#supported-formats) explains how to interpret each source.

## Development

[Contributing](CONTRIBUTING.md) · [Security and privacy](SECURITY.md) · [MCP contract in Spanish](specs/001-tandem-glucose-mcp/contracts/mcp-tools.md) · [Format references](specs/001-tandem-glucose-mcp/research.md)

The project uses the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) and [GitHub Spec Kit](https://github.com/github/spec-kit). The repository includes original code and synthetic fixtures.
