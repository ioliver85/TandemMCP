# Historical analysis

[Home](../README.md) · [Español](analysis.es.md)

Run `uv sync --locked` and restart the MCP client. The four original tools remain available alongside 18 analytical tools. Try `uv run --locked python examples/analysis_demo.py` and open `build/demo.html`. This replaces that demo file using an isolated synthetic history. It never opens the personal database.

## Query

Use ISO timestamps with offsets. All windows include the start and exclude the end. Analytical windows may span 366 elapsed days each. Raw history and timeline retain their 30-day limit. Outputs use UTC and local grouping defaults to Europe/Madrid. Global import and latest measurement timestamps are distinct.

Ask the client to compare weekdays against weekends for the same month, check coverage, and identify which hours contributed most to the overall time-in-range change. Example for `compare_periods`:

```json
{
  "start": "2026-01-01T00:00+01:00", "end": "2026-02-01T00:00+01:00",
  "options": {
    "tz": "Europe/Madrid", "low": 70, "high": 180,
    "weekdays": [1,2,3,4,5], "ref_weekdays": [6,7],
    "ref_start": "2026-01-01T00:00+01:00", "ref_end": "2026-02-01T00:00+01:00"
  }
}
```

All optional settings belong under `options`. The client schema lists the supported fields. Use `limit` (1–100, default 20) to bound details and narrow the window to inspect other examples. Day filters are ISO weekdays, Monday 1 through Sunday 7. Local hours `from_hour` and `to_hour` may cross midnight. Use `tag` to filter by diary entries and `ref_tag` for another group. Default reference is the immediately preceding equal duration.

| Tools | Scope |
| --- | --- |
| get_glucose_metrics | Numeric mean, population SD, CV, classic GMI, TBR, TIR, TAR and hourly p5/25/50/75/95. |
| compare_periods, compare_before_after_change | Current minus reference. Hourly TIR differences and contributions using the full period denominators. Split at `change_at` or the midpoint. |
| find_glucose_episodes, analyze_overnight, get_episode_context | Excursions, prior records, nights grouped by starting date (22–07 by default) and detailed curves up to 24 h. Clipped nights are flagged. |
| analyze_meals, compare_meals, get_post_bolus_response | Filter by `grams_min`, `grams_max`, `bolus_at`, or diary `meal_tag` at the exact bolus time. Use `ref_meal_tag` to compare. The last tool includes boluses without carbs. |
| analyze_control_iq | Recorded automatic boluses, their share of bolus units, consecutive sequences within `sequence_minutes` (120) and hourly basal delivery. |
| get_pump_settings_history, compare_pump_settings | Separate bolus fields from transcribed settings. Compare common fields in successive observations of the same profile and segment. Observation time may differ from activation time. |
| get_diary, compare_capillary, analyze_site_changes | Tagged entries, capillary minus nearest numeric CGM within `tolerance_minutes` (default 5, earlier wins ties), and three 24-hour intervals from each recorded change until the next change or query end. |
| find_similar_situations | One match per day, up to ten curves. Set `reference_at` inside the window or supply criteria. |
| detect_recurring_patterns | Low, high, automatic bolus and high after carb bolus by local hour. Default minimum three distinct days and 70% hourly sensor coverage. Post-bolus denominators require a carb bolus and adequate three-hour coverage. |
| prepare_clinical_review | Previous period, months, overnight data, meals, automatic boluses, settings, patterns, up to five longest excursions and questions for the visit. |

### Interpretation

- Estimate percentages from numeric readings using inclusive bounds, default 70–180 mg/dL. Multiply mmol/L by 18 during analysis. Raw readings retain original units. Count LO, HI and nonnumeric limits separately. Coverage is occupied five-minute slots from the query start. No interpolation. [Classic GMI](https://pubmed.ncbi.nlm.nih.gov/30224348/) uses 3.31 + 0.02392 × mean in mg/dL, only for at least 14 full days with 70% coverage and no excluded time slots. See the [international consensus](https://pmc.ncbi.nlm.nih.gov/articles/PMC6973648/).
- Excursions end at gaps over 7.5 minutes or nonnumeric readings. Observed duration runs from first to last sample. Descriptive thresholds `rapid_rate` and `prolonged_minutes` default to 3 mg/dL/min and 30 minutes. Shapes cannot establish a false alarm.
- Spanish bolus timestamps are completion milestones. Ingestion time is unknown. Use the latest baseline in the prior ten minutes, observed peak over four hours and hourly readings within five minutes. Review overlaps, coverage and truncated windows. Count only complete delivered basal intervals. Unknown bolus amounts suppress group totals. Missing records do not establish lack of treatment.
- Similarity filters include `hour`, `glucose_min`, `glucose_max`, `carbs_min`, `carbs_max`, `bolus_min`, `bolus_max`, `automatic_min`, `sd_max` and `trend`. Default lookback is three hours. Trends use ±5 mg/dL over about 15 minutes. A reference excludes its own date and matches the same local hour and available trend, preferring the closest glucose within ±20 mg/dL. Without a reference use the first match per day. Summarize follow-up of 1–6 hours with at least 70% coverage and a reading in the last five minutes. Associations provide historical context only.

## Diary

On Windows open [Diario-TandemMCP.cmd](../Diario-TandemMCP.cmd) after importing your history. This Spanish form uses the default local database and Madrid time. It automatically identifies the history.

- **Día completo** includes both dates. Use the same date twice for one day. Select **Sigue en curso** if the end is unknown. Later choose **Historial** and **Finalizar periodo…** to set the last day.
- **Franja horaria** includes the start and excludes the end. Select or type times and adjust the end date for overnight activities.
- **Momento puntual** records a single instant. **Comida con bolo** links a tag to a recorded bolus with carbohydrates. Reload boluses with **Cargar bolos** after changing the date. Filter meals by `meal_tag`.

In **Comida con bolo**, a blank tag defaults to `comida` in the form. Enter
optional first and second courses, dessert and notes (500 characters each).
Search any field under **Historial** and open the entry to review it. MCP
clients can read this text. Avoid names and identifying information.

For `meal`, `add_diary_event` and `update_diary_event` accept `first_course`,
`second_course`, `dessert` and `notes`. Omit a field to retain it or send an
empty string to clear it. Restart existing clients after upgrading.
Use `food` in `analyze_meals`, `get_post_bolus_response` or `compare_meals`
for a case-insensitive substring match in the three course fields, excluding
notes. Set `ref_food` in `compare_meals` to change the reference food.
For example, compare rice and pasta over the same date range. A match
describes the recorded menu. The timestamp belongs to the bolus and does
not confirm food intake.

Review and confirm before saving. Search, edit or remove annotations under **Historial**. Missing tags only indicate missing diary entries.

- In `get_glucose_metrics`, use `{"tag":"sports","tag_scope":"during"}` for recorded intervals. This default includes the full local day for point entries. Overlaps count once. Use `day` for all affected dates or `after` for the six hours following each end or point. Set `after_hours` from 1 to 48 and extend the query to include follow-up.
- In `compare_periods` use `{"tag":"ill","ref_tag_scope":"outside"}` and set `ref_start` and `ref_end` to the query bounds to compare against the remainder of the same window. In `analyze_control_iq` use `tag` and inspect `daily` for recorded boluses and basal deliveries.
- In `analyze_overnight` use `{"tag":"sports","min_duration_minutes":61}` for nights starting on dates with a completed session of at least 61 minutes. Add `"exclude_tag":true` for the other group.
- `get_diary` and timeline type `diary` include overlapping entries that began before the query. Outputs use an exclusive UTC `end_at` or `open_ended` for ongoing entries.

### Diary in chat

Connect a trusted client with `serve --allow-diary-writes` and your existing database arguments. Remove this flag and restart the connection to restore read-only mode. See [Security and privacy](../SECURITY.md).

- Use `add_diary_event` with `tag`, `mode` and `start`. Use `point` for one instant, `meal` for the exact timestamp of a unique carbohydrate bolus, `interval` for timed activities or `day` for inclusive calendar dates. Supply `end` or `open_ended=true` for a period. A day without either lasts one day. Repeating an identical entry returns `duplicate`.
- Use YYYY-MM-DD or ISO timestamps with offsets. Local times default to Madrid. Ambiguous times require an offset. Output ends are exclusive UTC timestamps.
- Fetch the current `event_id` with `get_diary` in any thread. Send changed fields to `update_diary_event`. Include a start when changing mode. Use `close_diary_event` with the last included date or end timestamp. Read the entry again if another client changed it.
- Call `delete_diary_event` first with only the identifier. The client must show the preview and obtain explicit human confirmation. Then repeat in the same session with the same identifier and the single-use `confirmation_token` within five minutes.

## Operator-controlled imports

Store CSV files outside the repository and watched folder. Use the exact pump serial for this database. The following rows are synthetic. Tags and profile aliases are exposed to the client, so keep them anonymous. Tags allow 1–32 lowercase ASCII letters, digits, hyphens or underscores.

For whole days specify a zone such as `--tz Europe/Madrid` and enter the last included date. Omit the end and set `open_ended` to `true` for ongoing periods. Omitting `mode` retains point entries.

```csv
series,at,kind,tag,mode,end_at,open_ended
DEMO,2026-12-13,diary,ill,day,2026-12-16,
DEMO,2026-12-13T17:30,diary,sports,interval,2026-12-13T19:00,
DEMO,2026-12-17,diary,cold,day,,true
```

Point entries and other records

```csv
series,at,kind,tag,value
DEMO,2026-01-20T17:00+01:00,diary,sports,
DEMO,2026-01-20T20:00+01:00,diary,pizza,
DEMO,2026-01-20T22:00+01:00,capillary,,110
DEMO,2026-01-21T07:00+01:00,site_change,,
```

Transcribe the pump settings report into a second file. Use segment HH:MM, basal U/h, ratio g/U, target mg/dL and correction factor mg/dL per U. The native clipboard format has not been validated.

```csv
series,at,kind,profile,segment,basal_rate,carb_ratio,target_mg_dl,correction_factor
DEMO,2026-01-20T12:00+01:00,settings,A,07:00,0.5,15,110,50
DEMO,2026-01-30T12:00+01:00,settings,A,07:00,0.5,14,110,50
```

```sh
uv run --locked tandem-mcp import-context diary.csv --tz Europe/Madrid --lang en
uv run --locked tandem-mcp import-context settings.csv --tz Europe/Madrid --lang en
```

Explicit timeline types include `diary`, `site_change`, `capillary`, `settings` and `bolus_settings`. To backfill previously discarded bolus fields, extract the bolus CSV and reimport it using `import-csv` with the original timezone. The watcher skips identical ZIPs. Only if the separate glucose file is confirmed capillary use `import-csv BG.csv --tz Europe/Madrid --confirm-capillary`. The watcher continues to skip these readings. The additional formats have synthetic coverage.

## Offline report

```sh
uv run --locked tandem-mcp report review.html --start 2026-01-01T00:00+01:00 --end 2026-02-01T00:00+01:00 --tz Europe/Madrid --lang en
```

Choose a new file in an existing folder. Use **Print / PDF → Save as PDF**. Compatible MCP Apps clients can display interactive curves in chat. Other clients receive structured results. HTML includes the underlying query data. Protect both files as unencrypted health data and review client privacy settings before connecting personal records.
