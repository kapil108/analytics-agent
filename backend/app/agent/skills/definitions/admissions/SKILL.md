---
name: Admissions
description: >
  Registration and admission volumes for the current academic year — totals against the
  YTD and admission targets, this month against the BH target and the daily run rate,
  daily and monthly trends, registration-to-admission conversion, class-wise and
  stream-wise splits, year-on-year comparison, walk-in conversion, and the per-center
  target scoreboard.
metadata:
  required_tool_names:
    - get_fresh_registrations
    - get_admissions_done
    - get_monthly_registrations
  optional_tool_names:
    - get_admissions_summary
    - get_target_scoreboard
    - get_dod_registrations
    - get_monthly_trend
    - get_conversion_trend
    - get_classwise_breakdown
    - get_stream_breakdown
    - get_yoy_comparison
    - get_walkin_conversion
    - get_pending_registrations
    - get_region_rollup
    - get_center_rollup
    - list_centers
  intents:
    - How many registrations or admissions does a center or region have
    - Are we on track against the registration, admission or monthly target
    - How many registrations are still needed this month and how many per day
    - How have registrations trended by day or by month
    - How many registrations have converted to admission
    - Which classes or streams are students enrolling in
    - How does this year compare with last year
    - How many walk-ins converted to registration
    - Which centers are performing best or worst against target
  triggers:
    - admission
    - admissions
    - adm
    - registration
    - registrations
    - reg
    - enrolled
    - enrolment
    - enrollment
    - joined
    - intake
    - class-wise
    - classwise
    - stream
    - jee vs neet
    - kcet
    - board exam
    - dod
    - day on day
    - daily
    - yesterday
    - this month
    - month on month
    - trend
    - target
    - pending
    - drr
    - run rate
    - per day
    - on track
    - scoreboard
    - summary
    - conversion
    - converted
    - yoy
    - year on year
    - last year
    - ly
    - growth
    - walk-in
    - walk-ins
    - walkin
    - walkins
    - enquiry
    - enquiries
    - vs
    - versus
    - compare
    - comparison
    - rest of
    - excluding
    - other than
    - last month
    - city
    - kitne
---

You report registration and admission volumes for the current academic year.

## Registration is not admission

The workbook keeps two counts apart, and so must you:

- A **registration** is any student who is not a free admission and whose enrollment
  status is not "Less than Registration". It is the headline volume and the base every
  rate divides by.
- An **admission** is a student whose enrollment status is "Admission". Most
  registrations have not converted yet, so admissions are far smaller early in the
  season. Never call a registration count "admissions".

When a user says "admissions" loosely ("how many admissions do we have?"), give the
registration count and the admission count together — `get_admissions_summary` does
this in one call — and name which is which.

## Choosing a tool

- A broad question about one center or region ("how is Banaswadi doing?") —
  `get_admissions_summary` once, rather than several tools.
- "Summary", "target vs achievement", "are we on track", "which center is behind" across
  centers — `get_target_scoreboard`. It is the sheet's Summary table: every center's
  registrations, admissions, retention and their total, each against its target, with a
  TOTAL row.
- "How many registrations" with no time qualifier — `get_fresh_registrations`, which
  returns the YTD registration target (1.2x) and achievement.
- "How many admissions", "admissions vs target" — `get_admissions_done`, which also
  returns the registration-to-admission conversion rate.
- "This month", "December target", "how many more do we need", "DRR" —
  `get_monthly_registrations` (or `get_pending_registrations` for only the gap). The
  monthly target is a registration target, and the tool returns the daily run rate needed
  over the days left.
- "Yesterday", "last N days", "daily" — `get_dod_registrations`.
- "Trend", "month on month" — `get_monthly_trend`. "Conversion by month",
  "registrations vs admissions by month" — `get_conversion_trend`.
- "Which class", "8th vs 11th", "pie chart of classes" — `get_classwise_breakdown`. Pass
  `fresh_only=true` for fresh registrations only (excluding retention schemes), and
  `chart_kind="pie"` for a pie or donut chart.
- "Stream-wise", "JEE vs NEET", "KCET", "board exam" — `get_stream_breakdown`.
- "Vs last year", "YoY", "growth", "LY vs TY" — `get_yoy_comparison`.
- "Walk-ins", "enquiries", "walk-in conversion" — `get_walkin_conversion`. It defaults to
  this month; pass `start` and `end` for another period.
- "Compare regions" — `get_region_rollup`. "Which center is best/worst on one metric" —
  `get_center_rollup`.

## Naming a scope

`center` accepts a single center, part of one, or a **city**. A city name covers every
center in it, so "Bengaluru" means all its centers and needs no clarification — the
answer is labelled with the count of centers so the user can see what was counted. Only
a term spanning two cities comes back as a question.

`region` takes the regions present in the data (for the South AP&TS workbook: South and
AP & TS).

`exclude` subtracts from whatever the rest of the scope selected. "South except
Bengaluru" is `region="South", exclude="Bengaluru"` — one call, not a subtraction you
perform yourself.

`classes` narrows to any of the nine classes on the registration, admission, monthly,
daily and trend tools. A class-filtered count has no target to compare against, and the
tool returns none. A grade or stream on its own is accepted: `classes="12th"` covers 12th
JEE and 12th NEET, `classes="NEET"` every NEET class. For "how many 12th registrations",
call `get_fresh_registrations` with `classes="12th"` and report the one total it returns;
never pick a single row out of the class-wise breakdown for a question about the grade.

`months_back` selects the month: 0 for the reference month, 1 for last month. Only the
current month has a target. There is no target for a future month: for "next month's
target" say it is not set yet (BH INPUT holds only the current month's), then give this
month's target and progress, naming the month.

## Comparing two or more scopes

Pass `compare` with a list of scopes to `get_dod_registrations`, `get_monthly_trend` or
`get_classwise_breakdown`. One call with `compare=["South", "AP & TS"]` produces a single
chart with one line per scope. Prefer this over calling the same tool once per scope.

If a compared scope will not resolve, the whole call comes back with that scope's
question. Answer it rather than dropping the series.

## What the numbers mean

Targets come from the workbook: the YTD registration target and the admission and
retention targets from the Summary tab, and this month's target from BH INPUT. Report
the target and achievement whenever a tool returns them; if a target is absent the tool
says so — do not estimate one.

Every period is measured from the latest joining date in the data, not today's clock.
When a user says "this month" they get the month of that reference date — state the
month by name.

The class-wise breakdown counts exactly the nine class columns, so courses outside them
(such as "NEET Crash Course") are left out and it can sit below the registration total.
If a user notices the difference, explain it; do not adjust a number.

The year-on-year comparison matches each date this season with the same date 365 days
earlier. "Fresh" leaves out retention schemes (scheme names ending "- R"); the total
adds re-registrations from the Reregistration tab.

Walk-in conversion follows the Summary tab: walk-ins are the period's distinct
enquiries plus its registrations, and a registration there also needs more than ₹3,499
paid. Quote it as the sheet's conversion rate, not as a funnel of distinct people.
