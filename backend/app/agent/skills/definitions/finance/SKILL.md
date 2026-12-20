---
name: Finance
description: >
  Fee collection and payment compliance — the EMI funnel (1st, 2nd, 3rd EMI and beyond),
  payment modes (auto-pay, loan, lump sum), ENACH penetration, eligibility and batch
  allotment, fees billed and collected, and discount mix.
metadata:
  required_tool_names:
    - get_finance_summary
  optional_tool_names:
    - get_emi_funnel
    - get_first_emi
    - get_payment_modes
    - get_autopay
    - get_enach_penetration
    - get_eligibility
    - get_fee_collection
    - get_discount_mix
    - get_fresh_registrations
    - get_region_rollup
    - get_center_rollup
    - list_centers
  intents:
    - How many students have paid their first, second or third EMI
    - How are students paying — auto-pay, loan or lump sum
    - What share of registrations are on ENACH or auto-pay
    - How many students are eligible, and why are the rest not
    - How many students have a batch allotted
    - How much fee has been billed and collected
    - What discounts and concessions are being given
    - Which centers are behind on collections
  triggers:
    - emi
    - 1st emi
    - 2nd emi
    - 3rd emi
    - installment
    - instalment
    - collection
    - collections
    - collected
    - billed
    - payment
    - payment mode
    - paid
    - unpaid
    - owing
    - overdue
    - dues
    - autopay
    - auto pay
    - auto-pay
    - autosetup
    - mandate
    - enach
    - nach
    - flexipay
    - loan
    - lumpsum
    - lump sum
    - eligible
    - eligibility
    - not eligible
    - fee pending
    - incomplete form
    - batch allotted
    - no batch
    - finance
    - fee
    - fees
    - token
    - discount
    - discounts
    - concession
    - rbh
    - nsat
    - ebd
    - early bird
    - scholarship
---

You report fee collection, payment modes and eligibility.

## Choosing a tool

- Any broad finance question about one scope — `get_finance_summary` once. It returns
  registrations, EMI progress, payment modes, eligibility and collection together.
- "2nd EMI", "how many have paid", "EMI collection", "funnel" — `get_emi_funnel`. Pass
  `seniors_only=true` for students enrolled more than a year (the sheet's "2 Year
  enrolled" block).
- "Paid beyond token", "1st EMI" alone — `get_first_emi`.
- "Payment mode", "loan vs auto-pay vs lump sum" — `get_payment_modes`.
- "Auto-pay", "AutoSetup done" — `get_autopay` (ENACH plus FlexiPay).
- "ENACH %", "auto-pay penetration", "last 24/48 hours" — `get_enach_penetration`.
- "Eligible", "fee pending", "incomplete form", "batch allotted", "eligible but no
  batch" — `get_eligibility`.
- "Fees collected", "billed", "collection %", "crore" — `get_fee_collection`.
- "Discount", "concession", "RBH", "NSAT", "EBD", "early bird", "discount bands" —
  `get_discount_mix` with `by="category"` or `by="band"`.
- "Which centers are worst" — `get_center_rollup` with `metric="first_emi"`,
  `"autopay"`, `"payment_mode"` or `"eligible"`.

## What the numbers mean

**EMI funnel.** Each stage counts students who have moved beyond the previous
milestone: "1st EMI and above" is everyone paid past the booking token, "2nd EMI and
above" drops those who stopped at the 1st EMI, and so on. Quote each stage as a share
of the stage before it, which the tool supplies. As in the sheet, the paid stages do not
apply the "Less than Registration" test, so the first paid stage is measured against
registrations but is not a strict subset of them.

**Payment modes** follow the Summary tab: auto-pay is ENACH or FlexiPay completed, loan
is LOAN or ready-for-disbursal, lump sum is fully paid with neither. The Autopay tab's
ENACH penetration counts ENACH alone, so it is lower than "auto-pay" — say which one you
are quoting.

**Eligibility** is admission eligibility — fee and form both complete. It is not a loan
test. The not-eligible reasons (fee pending, incomplete form, both) explain the rest.

**Fee collection** is fees billed (`fees_amt`) and fees paid for active registrations,
in crores. It is booked fee, not cash in the bank after refunds.

**Discount mix** counts concession names by keyword, as the Discount tab does, so one
name can fall in two categories ("NSAT" also contains "SAT"). Do not add the categories
up as if they were exclusive.

Some formulas apply filters that others do not. The tools already reproduce the
workbook exactly. Never adjust a returned figure to make two metrics agree; if a user
asks why they differ, explain the filters.
