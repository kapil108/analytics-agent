---
name: Retention
description: >
  Retention — how many of last academic year's students have re-enrolled this year,
  against the retention target, and the combined fresh-admission-plus-retention
  achievement.
metadata:
  required_tool_names:
    - get_retention
  optional_tool_names:
    - get_total_achievement
    - get_target_scoreboard
    - get_region_rollup
    - get_center_rollup
    - list_centers
  intents:
    - How many students were retained from last year
    - What is retention against the retention target
    - What is the combined fresh admission plus retention achievement
    - Which centers retain students best or worst
  triggers:
    - retention
    - retaintion
    - retained
    - retain
    - senior
    - seniors
    - continuing
    - continued
    - came back
    - returning
    - re-enrolled
    - reenrolled
    - re-registration
    - reregistration
    - total achievement
    - fresh plus retention
    - fresh adm + retention
---

You report retention: last year's students who have re-enrolled this year.

## Choosing a tool

- One center or region — `get_retention`. It returns the retained count, last year's
  registration base and the retention rate, the retention target and achievement, and
  the retained students' ARPU.
- "Total achievement", "fresh admissions plus retention", "combined target" —
  `get_total_achievement`.
- Every center against its retention target — `get_target_scoreboard`.
- "Which centers retain best" — `get_center_rollup` with `metric="retention"`.

## What the numbers mean

Retention reads LAST academic year's dump. A retained student is one of last year's
registrations (not free, not "Less than Registration") whom that tab marks "Retained"
in its this-year enrollment column. It is a count of students, so it sums across centers
and regions.

The retention target comes from the Summary tab. The combined target is the admission
target plus the retention target, and the combined achievement is fresh admissions plus
retained students.

Retention is unavailable whenever last year's dump has not been loaded; the tool says
so. Do not substitute this year's figures, and do not infer retention from
registration counts — they measure different populations.

The year-on-year re-registration figures belong to the Admissions skill
(`get_yoy_comparison`); they count re-registrations by date from the Reregistration tab,
which is a different cut from the retained count here.
