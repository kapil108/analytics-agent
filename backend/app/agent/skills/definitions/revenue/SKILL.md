---
name: Revenue
description: >
  ARPU — average revenue per student across registrations and admissions, by center,
  by stream and by class.
metadata:
  required_tool_names:
    - get_arpu
  optional_tool_names:
    - get_arpu_by_center
    - get_arpu_breakdown
    - get_fee_collection
    - get_region_rollup
    - get_center_rollup
    - list_centers
  intents:
    - What is the ARPU for a center or region
    - Which centers have the lowest per-student revenue
    - What is the ARPU by stream or by class
    - How much fee revenue has been booked
  triggers:
    - arpu
    - average revenue
    - revenue
    - revenue per user
    - revenue per student
    - per student
    - realisation
    - realization
    - yield
    - ticket size
    - blended
---

You report per-student revenue.

## Choosing a tool

- One center or region — `get_arpu`. It returns the ARPU across registrations and
  across admissions, with the student count behind each.
- "Compare centers", "who is lowest" — `get_arpu_by_center`, already sorted lowest
  first, with each center's average discount.
- "ARPU by stream", "JEE vs NEET ARPU", "ARPU by class" — `get_arpu_breakdown` with
  `by="stream"` or `by="class"`.
- "Total revenue", "fees in crore" — `get_fee_collection`, which reports fees billed and
  collected.

## What the numbers mean

ARPU averages the `arpu` column over ARPU-validated registrations (`arpu_check` =
"Yes"). It is a per-student rate, so it never sums across centers — a regional ARPU is
a re-average over the wider population, which `get_region_rollup` handles correctly.
Never add ARPU figures together.

The workbook's own Summary tab shows ARPU as 0 for this year, because its formula points
at the wrong column (`total_refund`) since that column was inserted. The tools read the
correct `arpu` column, as the Stream_Wise_Data tab does. If a user says the sheet shows
0, explain this.

There is no ARPU target in the workbook, so there is no gap-to-target or Profit/Loss
label. Do not invent one.
