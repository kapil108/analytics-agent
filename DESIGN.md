# Analytics & Finance AI Agent  Design & Architecture Spec

_Status: implemented. Derived from a grilling session on 2026-07-19 and `Business_Logic_Report_DETAILED.pdf`._

_Sections 1, 4, 5 and 6 still describe the system as built. Section 2 is preserved as the
original decision record; where implementation changed a decision, §2.1 says so and why.
The current code layout is documented in [backend/README.md](backend/README.md)._

## 1. Purpose

A **read-only** ("Action = none") conversational AI agent that answers natural-language
questions about the South and AP&TS student-admissions business (the AY'27 South AP&TS Report workbook), by running the
**deterministic "blackbox" business logic** (the COUNTIFS/AVERAGEIFS rules from the business-logic
report) against a fresh daily data dump. Answers may include prose, a masked 5-row data preview,
tables, and matplotlib charts � all streamed into a chat window.

The agent **never writes** anything back to the source and **never invents a number**.

## 2. Decisions Locked (from grilling)

| # | Area | Decision |
|---|------|----------|
| 1 | Deliverable shape | **Standalone app** (own TS frontend + FastAPI backend + Ollama). Highspot ChatUI/SSE contract used as a *reference*, not a hard dependency. |
| 2 | Data source | **Google Sheets API** (service account), pulled each morning. |
| 3 | Storage / compute | **DuckDB** � each tab ? a table; every rule ? parameterized SQL. |
| 4 | Blackbox binding | **Fixed, sealed parameterized tools.** The LLM only selects a tool + extracts params; it never writes SQL. Numbers are always exact and auditable. |
| 5 | "RAG" role | **No vector DB.** Data dictionary + tool catalog live in the system prompt (small enough). Grounds tool selection + answers definitional questions. |
| 6 | LLM | **Qwen2.5** via Ollama (14B or 32B depending on VRAM). |
| 7 | Streaming | **v2-style SSE**: `renderState` + `state-delta` (RFC-6902 JSON Patch) + `text-message-*` token deltas. |
| 8 | Chart delivery | **matplotlib server-side ? PNG ? base64 data-URI** in an `image` content block. No file lifecycle. |
| 9 | Viz triggers | **Per-output tools**: `preview_columns`, `get_metric` family, `plot_trend`. LLM chooses. |
| 10 | Guardrails | **LLM-Guard both directions.** Input: prompt-injection/jailbreak/topic. Output: aggregates only; row-level `student_name`/`regno` **masked**. PII stays internal for computation. |
| 11 | Memory | **Persisted** conversation history in SQLite/DuckDB keyed by `conversationId`; backend is source of truth, UI history is a hint. |
| 12 | Tabs ingested | `RD26_DUMP`, `RD25_DUMP`, `Finance Dump`, **plus a targets table**. |
| 13 | Targets | Ingest a targets table (center/region/class) so % achievement, pending-to-target, ARPU delta/profit-loss work. |
| 14 | Scheduling | **APScheduler** morning job **replaces** working tables + manual `POST /refresh`. No multi-day snapshots (trends come from `joining_date`). |
| 15 | Reference date | Anchored to **data**: `reference_date = MAX(joining_date)` in current `RD26_DUMP` (like sheet `B1`). "Yesterday"/"this month" derive from data, not server clock. |
| 16 | Frontend | **React + Vite + TypeScript + Tailwind**; block-renderer registry + SSE/JSON-Patch client. |
| 17 | Auth / deploy | **User table** auth (bcrypt + token, per-user audit trail), internal GPU VM behind VPN. SSO/OIDC deferred. |
| 18 | Tool scope (v1) | **Full catalog** � every PDF metric + preview + plot + roll-ups. |
| 19 | Transparency | **Answer + concise provenance** (tool, filters applied, reference date). |
| 20 | Ambiguity | Resolve against a center/region registry; **clarify** on multiple/no match; default missing time period to reference-date MTD (and say so). |
| 21 | Out-of-scope | Answer definitional questions from the data dictionary; **honestly decline** causal/predictive/unrelated; never fabricate. |
| 22 | Data fidelity | **Replicate each formula EXACTLY per-metric** (`>3498` vs `>=3498`, `"False"` string vs `FALSE` bool, `*token*`, `*Disbural*` typo). Parity with the sheet is the goal, not "fixing" it. |
| 23 | Validation | **Golden-parity harness**: assert each tool == sheet's computed values per center/metric on each refresh; alert on drift. |
| 24 | Language | Accept English + Hindi/Hinglish; reply in user's language; **Indian money formatting** (?, lakhs/crores). |

## 2.1 Amendments During Implementation

| # | Original | Now | Why |
|---|----------|-----|-----|
| 3 | DuckDB for everything | **DuckDB for analytics, SQLite for app state** | The analytics file is dropped and rebuilt by every refresh. Users, chat history and conversation memory cannot live in a file that gets replaced. `core/migrate.py` moves pre-split state across once. |
| 4 | Sealed tools the LLM selects | **Unchanged, with the seam moved**: logic in `analytics/`, tools are validating wrappers | Eight of 36 tools are composites that fan out over the others, so the logic must be callable from Python, not only from the model. Thresholds are declared once in `analytics/filters.py`; a test fails the build if a threshold literal appears under `agent/tools/`. |
| 12 | `RD26_DUMP`, `RD25_DUMP`, `Finance Dump` + assumed `Targets` tab | **The AY'27 South AP&TS workbook**: `AY27` → `current_year`, `AY26` → `last_year`, `Summary` → `targets`, `BH INPUT` → `monthly_targets`, `walkins`, `Reregistration` | The business moved to one workbook per academic year. Finance columns now live in the AY27 tab itself, and the real targets are the Summary dashboard (YTD) plus BH INPUT (this month). A new year is `ACADEMIC_YEAR` plus two tab names. |
| 22 | `>3498` vs `>=3498` per metric | **Registration = not free and enrollment status not "Less than Registration"**; walk-in conversion = `fees_paid > 3499` | These are the AY27 Summary formulas. The old fee thresholds no longer appear in the sheet. |
| 6 | Qwen2.5 via Ollama | **Any OpenAI-compatible endpoint**, defaulting to OpenRouter's free tier | Native tool-calling made the provider interchangeable. This paid off sooner than expected: GitHub Models, the original default, was retired on 30 July 2026, and moving off it cost three env vars and no code. The one hard requirement is native tool calling — the loop has no text-parsing fallback. |
| 8 | matplotlib → base64 PNG image block | **Native `chart` content blocks rendered by Recharts** | A PNG cannot be hovered, resized or read by a screen reader, and it put a plotting library and font cache in the request path. The chart now ships as the tool's own data plus a `ChartSpec`. |
| 11 | Persisted transcript keyed by conversation | **Transcript plus explicit memory slots** | A follow-up needs the center, region and metric under discussion — a handful of short values. Storing them explicitly makes "and for Chennai?" work, and makes what was inherited visible in provenance instead of silently scoping a number. |
| 14 | APScheduler morning job | **Catch-up scheduler** driven by a persisted `last_success` | A cron-style job that fires at 08:30 does nothing if the process was down at 08:30. Comparing against the last elapsed cutoff refreshes exactly once, and immediately after a restart. Ingestion also does not fabricate data when the source fails: the run is recorded as failed and the previous data stands. |
| 23 | Golden-parity harness | **Invariant harness in place; golden values pending the workbook export** | The invariants (ratios stay fractions, parts sum to the whole, scoped counts never exceed global) catch filter drift today. `GOLDEN` in `tests/test_parity.py` is the one dict to fill for cell-for-cell agreement. |

## 3. Architecture

```
??????????????????????????????????????????????????????????????????
? Frontend � React + Vite + TS + Tailwind                         ?
?  � Chat view                                                    ?
?  � SSE client ? applies JSON-Patch to renderState              ?
?  � Block-renderer registry: text | table | image | code        ?
??????????????????????????????????????????????????????????????????
                ?  POST /chat/stream (SSE)  �  POST /chat (REST)
                ?  simple-auth token
??????????????????????????????????????????????????????????????????
? Backend � Python FastAPI                                         ?
?                                                                 ?
?  Chat layer:  agent loop (NVIDIA NIM, OpenAI-compatible)      ?
?    � system prompt = data dictionary + tool catalog            ?
?    � LLM-Guard (input + output scanners, PII masking)          ?
?    � SSE emitter (v2 events + state-delta)                     ?
?    � conversation store (SQLite/DuckDB)                        ?
?                                                                 ?
?  Blackbox tools (sealed):  metric fns ? parameterized DuckDB   ?
?    � center/region registry resolver                          ?
?    � matplotlib chart renderer ? base64 PNG                   ?
?                                                                 ?
?  Data layer:  DuckDB (AY27, AY26, targets, walkins, rereg)    ?
?                                                                 ?
?  Ingestion:  APScheduler morning job + POST /refresh           ?
?    � Google Sheets API pull ? Pydantic validate ? replace      ?
?    � parity harness (golden values) ? drift alert              ?
???????????????????????????????????????????????????????????????????
```

### 3.1 Engine: Router -> Skill -> Tool -> Analytics (implemented)

The flat agent was replaced by a layered engine, held together by three contracts:

- **A skill is data.** `agent/skills/definitions/<id>/SKILL.md` — YAML frontmatter naming
  the tools it may call, plus `intents` and `triggers` for the fallback router, and a
  markdown body used verbatim as prompt text. Seven skills: Admissions, Finance, Revenue,
  Retention, Cancellations, Data Explorer, and Knowledge (definitions, greetings, honest
  out-of-scope; no tools). Adding a skill is adding a file.
- **A tool is a validated wrapper.** `@tool(name, description, ParamsModel)` derives the
  OpenAI function schema from a pydantic model and validates arguments before any SQL
  runs, so a hallucinated argument becomes a corrective message rather than a wrong
  number. 36 tools, all one-liners delegating to analytics.
- **`ToolResult` is the universal envelope.** `ok` with `values`, an optional table and
  `ChartSpec`, and a `Provenance`; or not-ok with `unavailable_reason` (source missing) or
  `clarification` (ambiguous center).

The **router** (`agent/router.py`) picks exactly one skill and never answers. It prefers an
LLM choice and falls back to scoring the frontmatter triggers and intents, so routing
still works with no model reachable.

### Request flow
1. User asks a question -> frontend `POST /chat/stream`.
2. Guardrails scan the input (injection, jailbreak).
3. Memory loads the center/region/metric slots for the conversation.
4. **Router** picks one skill (LLM, keyword fallback); the UI shows the decision.
5. **Loop** (`agent/loop.py`) runs a capped tool-calling loop offering only that skill's
   tools. Omitted center/region are inherited from memory, and every inheritance is
   recorded in provenance.
6. Each **tool** validates its arguments and delegates to a sealed **analytics** function,
   which runs parameterised DuckDB SQL anchored to the reference date. Ambiguous centers
   come back as a clarification; missing sources as an explicit decline.
7. The model composes prose from the returned `ToolResult`s; guardrails mask residual PII.
8. **Runtime** turns each result into native `table` and `chart` blocks, prepends a
   staleness note when the refresh is overdue, and appends the provenance line.
9. Backend streams `run-started -> thinking-start -> processing-status (per tool call) ->
   thinking-end -> state-delta (chart/table blocks) -> text-message-* deltas ->
   state-delta (provenance) -> run-finished`.
10. Frontend applies the JSON patches and renders blocks incrementally.

### 3.2 Repo structure (implemented)
Layered top -> bottom by dependency: `api/` (HTTP) -> `agent/` (router, skills, tools,
loop, memory) -> `analytics/` (sealed logic) -> `data/` (sources, ingestion, availability,
registry, reference date) -> `core/` (config, DuckDB, SQLite, security), plus
`guardrails/` (cross-cutting input/output safety) and `streaming/` (SSE). See
[backend/README.md](backend/README.md).

## 4. Tool Catalog (v1 � full)

All tools honor the standard filter set unless noted, and each replicates its source formula **exactly**.

**Metric tools** (names as the model sees them; logic in `backend/app/analytics/`)
- Registrations and admissions: `get_fresh_registrations` (YTD vs Summary target),
  `get_admissions_done`, `get_monthly_registrations` (this month vs BH INPUT target, with
  pending and daily run rate), `get_dod_registrations`, `get_monthly_trend`,
  `get_conversion_trend`, `get_classwise_breakdown`, `get_stream_breakdown`,
  `get_yoy_comparison` (AY27 vs AY26, re-registrations from the Reregistration tab),
  `get_walkin_conversion`, `get_pending_registrations`, `get_admissions_summary`.
- Finance: `get_payment_modes`, `get_autopay`, `get_enach_penetration`, `get_first_emi`,
  `get_emi_funnel`, `get_eligibility`, `get_fee_collection`, `get_discount_mix`,
  `get_finance_summary`.
- Retention and revenue: `get_retention` (from AY26), `get_total_achievement`
  (admissions + retention vs combined target), `get_arpu`, `get_arpu_by_center`,
  `get_arpu_breakdown`, `get_cancellations`, `get_cancellations_by_center`.
- Roll-ups: `get_region_rollup`, `get_center_rollup`, `get_target_scoreboard` (Summary
  A1:M18, including target-only centers such as Pondicherry).

**Utility tools**
- `preview_columns(table, n=5)` � masked sample (names/reg-numbers never projected).
- `describe_tables`, `list_centers`, `get_data_freshness` - schema and availability.
- `explore_data(sql, limit?)` � guarded ad-hoc `SELECT` for questions no metric tool
  covers: single statement, row-capped, PII columns denied, running on a read-only
  `ATTACH` with external file access disabled.
- Roll-ups: center ? region subtotal ? grand total for every metric, plus
  `get_target_scoreboard`.
- Charting is not a tool. Any metric result that is worth plotting carries a `ChartSpec`,
  and the runtime emits the chart block � so the model cannot choose to visualise
  something it did not measure.

## 5. Data-Fidelity Notes (must replicate, do NOT normalize)
- Registration (Summary!C2): `enrollment_status NOT ILIKE '%less%'` and `free_admission = FALSE`.
- Admission (Summary!F2): `enrollment_status = 'Admission'` only; not combined with the "less" rule.
- Retention (Summary!I2) is read from last year's tab (`AY26`): status "Retained".
- Walk-in conversion (Summary!C128) counts only registrations with `fees_paid > 3499`.
- Fresh vs retention schemes: a scheme name containing `- R` is a retention scheme.
- `newpayment_checks` wildcard `<>*token*` for the first-EMI milestone.
- Reference date = latest `joining_date` in AY27 (the sheet's `TODAY()-1`); "this month",
  "yesterday" and the daily run rate count from it, not from the server clock.
- BH INPUT's target column is named for its month ("December Targets"); a month with no
  matching target reports no target rather than last month's.
- Headers are year-stamped (`AY27 Enrollment Status`); the loader strips the year so code
  is year-free.

## 6. Guardrails & PII
- Aggregate-analytics posture: PII (name, regno) used internally for computation, **never emitted**.
- `preview_columns` and any row-level output mask/anonymize name + regno.
- Input scanners: prompt-injection, jailbreak, off-topic/toxic.
- Output scanners: PII leak, plus a final "no fabricated numbers" posture (numbers only ever come from tools).

## 7. Phased Build Plan

**Phase 0 � Foundations**
- Repo scaffold: `backend/` (FastAPI, DuckDB, Pydantic AI, LLM-Guard), `frontend/` (Vite React TS), shared type defs.
- Google Sheets service-account auth + `POST /refresh` pulling the current-year dump (then `RD26_DUMP`, now `AY27`) into DuckDB with Pydantic schema validation.
- Center/region registry from distinct data values.

**Phase 1 � End-to-end thin slice**
- One sealed tool (`fresh_registrations`) + `preview_columns`.
- Pydantic AI agent on Qwen2.5/Ollama with data-dictionary system prompt.
- v2 SSE streaming (`run-*`, `text-message-*`, `state-delta`) + React block renderer (text + table).
- Simple auth gate.

**Phase 2 � Full metric catalog**
- All admission/registration/monthly/DOD/classwise/finance/ARPU/cancellation tools + roll-ups.
- Targets table ingest ? % achievement / pending / ARPU delta / profit-loss.
- Last-year and finance ingest (then RD25 + Finance Dump; now AY26, with finance columns in AY27).
- Reference-date anchoring across all time-relative tools.

**Phase 3 � Visualization & polish** (done, via chart blocks rather than PNGs)
- Native `chart` blocks driven by each metric's `ChartSpec` (DOD, monthwise, classwise,
  region roll-ups).
- Provenance notes, ambiguity clarification flow, out-of-scope handling, Hinglish + Indian formatting.

**Phase 4 � Trust & ops**
- Done: invariant parity harness, refresh audit trail in `refresh_runs`, failure alerting
  (log + email), catch-up scheduler, guardrail and explorer-escape tests, freshness
  reporting on `GET /meta` with a staleness warning on every answer.
- Remaining: export golden values from the workbook into `GOLDEN` in
  `tests/test_parity.py` for cell-for-cell agreement, and deploy behind the VPN.

## 8. Resolved Configuration

### 8.1 Google Sheet + Targets (confirmed)
- Sheet ID + service-account credentials come from env: `GSHEET_ID`, `GOOGLE_APPLICATION_CREDENTIALS`.
  The workbook must be shared (Viewer) with the service account's `client_email`.
- Targets are the workbook's own dashboards, not a separate tab: `Summary` (YTD
  registration, admission and retention targets per center, ending at its TOTAL row) and
  `BH INPUT` (this month's target per center).

### 8.2 LLM - NVIDIA NIM (OpenAI-compatible)
- `nvidia/nemotron-3.5-lightning-30b-a3b`, falling back to `qwen/qwen4-35b-a3b`.
- Any OpenAI-compatible endpoint with native tool calling works (`LLM_BASE_URL`,
  `LLM_MODEL`); see RUNNING.md §2.
- Thinking is off except on the first tool-choosing step and the data-explorer skill,
  which keeps answers fast without losing accuracy.

### 8.3 Auth — User Table (free)
- v1 uses a **user table** (username + bcrypt-hashed password) in the app DB, session/JWT token gating all endpoints.
- Chosen over shared-secret because it gives a **per-user audit trail** (who queried what) — important with student PII.
- All three options are software-free; **SSO (OIDC)** is a later upgrade with no extra cost *if* the company IdP already exists. Deferred to post-v1.

### 8.4 Parity-Drift Alerts — Email + Log
- Golden-parity harness runs on every morning refresh.
- On drift: write a structured **log** entry (level=ERROR, per center/metric diff) AND send an **email** to a configurable recipient list (`ALERT_EMAIL_TO`, SMTP via env).
- No Slack in v1.
