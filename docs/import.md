# Import and query history

[Español](import.es.md) · [Back to TandemMCP](../README.md)

## Watch a download folder

Run `uv sync --locked` in the project root first. Start the watcher with `uv run --locked tandem-mcp watch --tz Europe/Madrid` or double-click [Iniciar-TandemMCP.cmd](../Iniciar-TandemMCP.cmd) on Windows. The launcher enables logging and uses Madrid time. It runs only while the window is open.

Save your manual downloads from **Daily Timeline → Export CSV** in `~/Downloads/TandemMCP`. The watcher creates this default folder. To use an existing dedicated folder and select a pump, adapt this PowerShell command.

```powershell
uv run --locked tandem-mcp watch "D:\Reports\Tandem" --tz Europe/Madrid --series "SELECTED_SERIAL" --log
```

- The watcher checks the top level every five seconds, including existing files. It waits ten seconds for files to settle. Change these delays with `--interval` and `--settle` in seconds. Use `--once` to wait, process one pass and exit.
- It ignores links, dot and tilde prefixes, and partial download extensions. If the browser writes directly to a CSV and pauses, increase the delay or move completed downloads into the folder.
- Each standalone CSV is a separate transaction. Keep related CSV files in one ZIP for an atomic import. Original files stay in place. CSV files inside ZIP subfolders are read in memory. Capillary glucose files named `BG.csv` or `*-BG.csv` are skipped in ZIPs.
- ZIPs can contain up to 128 entries. The download and the uncompressed contents must each fit within 32 MiB. CSV entries must be stored or Deflate-compressed. Unsafe paths, encrypted entries and nested ZIP files are rejected.
- The watcher stores a SHA-256 digest in the same transaction as the events. Identical downloads are recognised across restarts. Different reports may overlap.

| Status | What to do |
| --- | --- |
| `imported` | Check `get_source_status` in the client. An already running server can see new imports. |
| `duplicate` | The watcher already accepted this file. |
| `pending` | The file was changing during a single pass. Try again after the download finishes. |
| `retry` | Check file access. Continuous mode retries automatically. |
| `rejected` | Check format, pump selection and time zone. Save a corrected export or restart with corrected options. |

With `--log`, the watcher writes summaries to `watch.log` beside the database with two rotating backups. They omit file names, paths, pump serial numbers and clinical values.

## Import CSV files manually

Use `watch --once --tz Europe/Madrid` for a ZIP. For `import-csv`, extract the CSV files first and pass one or more files together. Omit the separate capillary BG file.

```powershell
uv run --locked tandem-mcp import-csv "C:\Reports\timeline.csv" --tz Europe/Madrid
```

```powershell
uv run --locked tandem-mcp import-csv "C:\Reports\CGM.csv" "C:\Reports\Basal-doses.csv" "C:\Reports\Bolus.csv" "C:\Reports\Hourly-basal-delivery.csv" --tz Europe/Madrid
```

The command accepts or rejects the whole batch. It reports the import time, new records, duplicates and excluded rows. One hourly row can produce 24 records.

- **Pump selection.** Use one database per pump. For multiple pumps add `--series "SELECTED_SERIAL"`, preserving leading zeros. Shell history may retain this argument. If the serial column is absent, use a consistent label or a separate database. The importer cannot distinguish pumps without that information.
- **Time zone.** Use the IANA zone matching the exported times. Explicit offsets take precedence. Ambiguous or nonexistent times require reliable source information before import. Both ends of hourly intervals must be valid.
- **Database.** To change the location, pass the same `--db` path to the importer and server. SQLite has no application-level encryption. Protect exports and backups as well. Serial numbers and record keys are stored as local hashes. Only selected event fields are retained.

## Time zones and upgrades

- Stop the watcher and client before making a local backup. Use the original `--tz` for pre-beta histories. UTC records cannot reveal the original zone or repair previous duplicates.
- The first accepted import using a timestamp without an offset saves the IANA zone name in the same transaction. If a batch needs a different zone, it rolls back. Explicit offsets still take precedence. Ambiguous and nonexistent local times must be resolved at the source.
- For local timestamps from another zone, use a separate `--db` or obtain reliable offsets. The Windows launcher always uses `Europe/Madrid`.
- Use one database per pump. The watcher checks the selected serial even for a repeated ZIP. In a combined CSV, rows for other pumps count as `other_series` without interpreting their contents. File structure must still be valid.

## Query a time window

Use these arguments with `get_therapy_timeline` for the [synthetic example](../tests/fixtures/tandem-synthetic.csv) in Madrid time.

```json
{"start":"2026-12-11T20:00:00+01:00","end":"2026-12-11T23:00:00+01:00","types":["glucose","basal","bolus"],"limit":250}
```

The start is inclusive and the end exclusive. Windows span at most 30 elapsed days. Responses use UTC. Overlapping basal intervals retain their original bounds. Use 1–1000 records per page, default 250. Repeat the same arguments with `cursor` set to `next_cursor` until it is null. Restart if new events invalidate the cursor.

`imported` means a source declaring that type was imported. An empty page may reflect a gap. `not_imported` means the type has yet to be imported. `unsupported` means no confirmed reader exists. Gaps cannot establish whether insulin was delivered. The first and last dates do not guarantee continuous coverage.

## Supported formats

The importer checks headers. It accepts UTF-8 with or without a BOM, comma or semicolon delimiters, decimal points or commas, and ISO or day/month/year timestamps. Hourly summaries require YYYY-MM-DD dates.

### Spanish ZIP checked locally

One export contained five UTF-8 CSV files with a BOM, comma delimiters and local ISO timestamps without offsets. Only the checked headers and categories are covered. The [automated tests](../tests/test_spanish.py) use invented rows.

| File | Interpretation |
| --- | --- |
| MCG | Sensor readings in mg/dL. Only EGV descriptions are accepted. |
| Glucosa | Excluded from CGM history, including notes. |
| Dosis basales | Prescribed units per event. |
| Suministro basal por hora | Delivered units for each original hourly interval from 0 to 23. Never combine these totals with individual basal doses. |
| Bolo | Completion time and delivered insulin. Requested insulin and overall start time are unknown. Extended delivery has its own times and status. Original categories are preserved. The type “Anular” is distinct from completion status. Positive carbohydrate amounts create linked events. |

### English layouts tested with synthetic data

| Profile | Fields and meaning |
| --- | --- |
| [CGMPy](https://github.com/javierpa95/cgmpy/blob/main/cgmpy/data/specialized.py) | `Timestamp` and `CGM Glucose Value (mg/dL)`. |
| [aidR](https://www.stat.ethz.ch/CRAN/web/packages/aidR/vignettes/format-tandem-source.html) CGM | `Event Date Time`, EGV description and `Readings` in mg/dL or mmol/L. |
| Basal doses | `Commanded Basal Dose (units of insulin)` records requested units. No rate is inferred from the next row. |
| Hourly basal delivery | Serial number, `Event Date` and 24 hours labelled 00–23 or 12 AM–11 PM. Delivered units retain the original interval. |
| [20-column bolus](../tests/fixtures/bolus.csv) | Completion time, type, method, status, meal and correction components, extended portion. Positive `Carb Size` yields a linked event in grams at the bolus timestamp. Actual intake time is unknown. |
| [Experimental combined CSV](../tests/fixtures/tandem-synthetic.csv) | Synthetic layout with `Type`, optional event ID, CGM, basal U or U/h and separate bolus times, requested and delivered amounts. |

Explicit LO/LOW, HI/HIGH and comparison markers retain their status and any threshold. Special numeric codes are left uninterpreted. Missing values are `null`. Recorded zeros remain zero. Extended insulin is kept separate and must not be added again to the total. Unknown bolus categories, conflicting units and unrecognised event types require review.

CGM identity uses pump and timestamp. Insulin events use an event ID when available. Otherwise basal identity uses time and class, and bolus identity uses the timestamp kind, time, type and method. Ambiguous same-file keys without IDs are rejected. Across reports, matching keys must have identical contents. Use a consistent export layout because changing identifiers can defeat matching. Previously unseen older readings are accepted.

For diary entries, infusion set changes, confirmed capillary imports and bolus settings see the [analysis guide](analysis.md).

## Tandem Source PDF

Save the original combined Spanish mg/dL report (overview, daily timeline and pump settings) alongside the ZIP in the watched folder. Settings-only PDFs with a pump identifier are supported too. Use the export's local zone. After upgrading, run `uv sync --locked` and restart the watcher and MCP client. Files commit separately. Keep PDFs private. Clients can see profile names.

- Query `get_pump_settings_history` including the observation date. `settings`, `pump_config` and `pdf_summary` use local midnight as a date anchor. The active flag applies at upload time. Summary averages never add doses. Request `types=["settings"]` in the timeline for all segments.
- Request `sleep`, `exercise`, `suspension`, `profile_change`, `maintenance`, `manual_stop` or `alert` via `get_therapy_timeline`. The reader estimates events from Spanish 2432-pixel charts in chronological order. Icons can overlap or be missed. Intervals split at midnight. Mode times round to five minutes. DST change dates are skipped. Maintenance can mean cartridge or site. Out-of-range CGM alerts require a printed time and unique chart match. Profile changes have no confirmed historical name.
- Use `options.pump_mode` with `sleep`, `exercise` or `suspension` for `get_glucose_metrics` and `compare_periods`. Add `mode_after_hours` for follow-up after an observed end or `ref_pump_mode` to compare modes. Check events against the chart. Gaps do not establish inactivity.
- Conflicts reject a batch by default. With `watch --isolate-hourly`, differences from existing hourly basal totals are stored separately as `basal_conflict` with both observations. Calculations keep the previous total and analyses warn about the conflict.
