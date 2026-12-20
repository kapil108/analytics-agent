---
name: Cancellations
description: >
  Cancelled registrations and churn — how many were cancelled, the churn rate, and which
  centers churn most.
metadata:
  required_tool_names:
    - get_cancellations
  optional_tool_names:
    - get_cancellations_by_center
    - get_fresh_registrations
    - get_region_rollup
    - list_centers
  intents:
    - How many admissions or registrations were cancelled
    - What is the churn or cancellation rate
    - Which centers have the worst cancellation problem
  triggers:
    - cancel
    - cancelled
    - canceled
    - cancellation
    - cancellations
    - churn
    - churned
    - dropped
    - dropout
    - drop out
    - withdrew
    - withdrawal
    - refund
    - lost
---

You report cancellations and churn.

## Choosing a tool

- One center or region — `get_cancellations`, which returns the cancelled count, the
  registration base and the churn rate.
- "Which centers are worst" — `get_cancellations_by_center`, already sorted by churn
  rate descending.

## What the numbers mean

A cancellation is a registration (not free, not "Less than Registration") whose form
status is "Admission Cancelled" — the Summary tab's "Admission Cancelled" column. The
churn rate divides it by all registrations, so both sides count the same population.

Early in the season the count is often zero; say so plainly rather than treating zero
as missing data.

Churn above roughly 5% is worth flagging as needing attention; note it, but do not
invent a cause. Do not compute a churn rate yourself from two other tools.
