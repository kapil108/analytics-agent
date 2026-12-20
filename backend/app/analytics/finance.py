"""Finance metrics from the Summary, Autopay, Discount and Working tabs.

Each function notes the filters its formula does and does not apply. Those
differences are deliberate and copied from the workbook: the EMI funnel's base drops the
"Less than Registration" test that every other count applies, and the Autopay tab counts
ENACH alone where Summary counts ENACH plus FlexiPay. Normalising them would change
published numbers.
"""
from __future__ import annotations

import datetime as dt

from ..data.reference_date import reference_date
from ..data.schema import TABLE_CURRENT
from . import admissions
from .filters import (ACTIVE, AUTOPAY, BATCH_ALLOTTED, BOTH_PENDING, ELIGIBLE, ENACH,
                      FEE_PENDING, INCOMPLETE_FORM, LOAN, LUMPSUM, NO_BATCH, NOT_FREE,
                      PAST_1ST_EMI, PAST_2ND_EMI, PAST_3RD_EMI, PAST_TOKEN, REGISTERED,
                      SENIOR, Scope, resolve_scope)
from .query import (avg_column, count_rows, fmt_int, fmt_pct, pct, provenance, require,
                    sum_column)
from .result import ChartSpec, ToolResult

_CRORE = 10_000_000


def _scoped(metric: str, center: str | None,
            region: str | None) -> tuple[Scope, ToolResult | None]:
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return Scope(), blocked
    scope = resolve_scope(center, region)
    if not scope.ok:
        return scope, ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)
    return scope, None


def _count(scope: Scope, *clauses: str) -> int:
    return count_rows(TABLE_CURRENT, [*scope.clauses, *clauses], scope.params)


# ---------- payment mode (Summary!N2:Q2) ----------

def payment_modes(center: str | None = None, region: str | None = None) -> ToolResult:
    """Registrations by payment mode: auto-pay, loan, lump sum. Summary!N2:Q2."""
    metric = "payment_modes"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    autopay_n = _count(scope, *REGISTERED, AUTOPAY)   # N2
    loan_n = _count(scope, *REGISTERED, LOAN)          # O2
    lump_n = _count(scope, *REGISTERED, LUMPSUM)       # P2
    total = autopay_n + loan_n + lump_n                # Q2
    base = admissions.registration_count(scope)
    rows = [["Auto-pay (ENACH / FlexiPay)", autopay_n, _pctstr(pct(autopay_n, base))],
            ["Loan", loan_n, _pctstr(pct(loan_n, base))],
            ["Lump sum (fully paid)", lump_n, _pctstr(pct(lump_n, base))],
            ["Total pay mode", total, _pctstr(pct(total, base))]]
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total)} of {fmt_int(base)} registrations at "
                 f"{scope.describe()} have a payment mode set up "
                 f"({fmt_pct(pct(total, base))}): {fmt_int(autopay_n)} auto-pay, "
                 f"{fmt_int(loan_n)} loan, {fmt_int(lump_n)} lump sum."),
        values={"value": total, "autopay": autopay_n, "loan": loan_n, "lumpsum": lump_n,
                "base": base, "rate": pct(total, base), "scope": scope.describe()},
        columns=["Payment mode", "Students", "% of registrations"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Payment mode", y=["Students"],
                        title=f"Payment modes — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], [*REGISTERED, AUTOPAY], scope,
                              row_count=total),
    )


def autopay(center: str | None = None, region: str | None = None) -> ToolResult:
    """Auto-pay set up: ENACH or FlexiPay completed. Summary!N2 ("AutoSetup done")."""
    metric = "autopay"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked
    clauses = [*REGISTERED, AUTOPAY]
    value = _count(scope, *clauses)
    base = admissions.registration_count(scope)
    rate = pct(value, base)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(value)} students at {scope.describe()} have auto-pay set up "
                 f"(ENACH or FlexiPay) — {fmt_pct(rate)} of {fmt_int(base)} "
                 f"registrations."),
        values={"value": value, "base": base, "rate": rate, "scope": scope.describe()},
        provenance=provenance(metric, [TABLE_CURRENT], [*scope.clauses, *clauses], scope,
                              row_count=value),
    )


def enach_penetration(center: str | None = None, region: str | None = None) -> ToolResult:
    """ENACH share of registrations, overall and for the last 48 and 24 hours.

    Autopay!B2:J2. That tab counts ENACH only (not FlexiPay), and its recent-window
    columns test enrollment status <> "Less" exactly — which excludes nothing — so they
    include "Less than Registration" rows. Both are reproduced as published.
    """
    metric = "enach_penetration"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    ref = reference_date()
    # The sheet's TODAY() is the day after the reference date.
    today = ref + dt.timedelta(days=1)
    windows = [("All registrations", None, list(REGISTERED)),
               ("Last 48 hours", today - dt.timedelta(days=2), [NOT_FREE]),
               ("Last 24 hours", today - dt.timedelta(days=1), [NOT_FREE])]
    rows = []
    for label, since, base_filters in windows:
        extra = ["joining_date >= ?"] if since else []
        params = [*scope.params, *([since] if since else [])]
        base = count_rows(TABLE_CURRENT, [*scope.clauses, *base_filters, *extra], params)
        enach = count_rows(TABLE_CURRENT,
                           [*scope.clauses, *base_filters, *extra, ENACH], params)
        rate = pct(enach, base)
        rows.append([label, base, enach, None if rate is None else round(rate * 100, 1)])

    overall = rows[0]
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(overall[2])} of {fmt_int(overall[1])} registrations at "
                 f"{scope.describe()} are on ENACH ({overall[3]}%); last 48 hours "
                 f"{rows[1][2]} of {rows[1][1]}, last 24 hours {rows[2][2]} of "
                 f"{rows[2][1]}."),
        values={"value": overall[2], "base": overall[1],
                "rate": pct(overall[2], overall[1]), "scope": scope.describe()},
        columns=["Window", "Registrations", "ENACH", "ENACH %"],
        rows=rows,
        provenance=provenance(
            metric, [TABLE_CURRENT], [*REGISTERED, ENACH], scope, row_count=overall[1],
            ref=ref, notes=["Autopay tab counts ENACH only, not FlexiPay",
                            "48h/24h windows do not exclude 'Less than Registration', "
                            "as in the sheet"]),
    )


# ---------- eligibility and batches (Summary!S2, U2, F101:L101) ----------

def eligibility(center: str | None = None, region: str | None = None) -> ToolResult:
    """Eligibility status of registrations, and batch allotment. Summary!S2..L101.

    "Eligible" means fee and form both complete — it is admission eligibility, not a
    loan test.
    """
    metric = "eligibility"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    base = admissions.registration_count(scope)
    eligible = _count(scope, *REGISTERED, ELIGIBLE)                # S2
    form = _count(scope, *REGISTERED, INCOMPLETE_FORM)             # G101
    fee = _count(scope, *REGISTERED, FEE_PENDING)                  # H101
    both = _count(scope, *REGISTERED, BOTH_PENDING)                # I101
    batch = _count(scope, *REGISTERED, BATCH_ALLOTTED)             # U2 / K101
    no_batch = _count(scope, *REGISTERED, ELIGIBLE, NO_BATCH)      # L101

    rows = [["Eligible", eligible, _pctstr(pct(eligible, base))],
            ["Not eligible: fee pending", fee, _pctstr(pct(fee, base))],
            ["Not eligible: incomplete form", form, _pctstr(pct(form, base))],
            ["Not eligible: fee and form", both, _pctstr(pct(both, base))],
            ["Batch allotted", batch, _pctstr(pct(batch, base))],
            ["Eligible but no batch", no_batch, _pctstr(pct(no_batch, base))]]
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(eligible)} of {fmt_int(base)} registrations at "
                 f"{scope.describe()} are eligible ({fmt_pct(pct(eligible, base))}); "
                 f"{fmt_int(fee)} fee pending, {fmt_int(form)} incomplete form, "
                 f"{fmt_int(both)} both. {fmt_int(batch)} have a batch; "
                 f"{fmt_int(no_batch)} are eligible but still without one."),
        values={"value": eligible, "eligible": eligible, "fee_pending": fee,
                "incomplete_form": form, "both_pending": both, "batch_allotted": batch,
                "eligible_no_batch": no_batch, "base": base,
                "eligible_pct": pct(eligible, base), "scope": scope.describe()},
        columns=["Status", "Students", "% of registrations"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Status", y=["Students"],
                        title=f"Eligibility — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], [*REGISTERED, ELIGIBLE], scope,
                              row_count=base),
    )


# ---------- EMI funnel (Summary!B154:L154, seniors B175:L175) ----------

def first_emi(center: str | None = None, region: str | None = None) -> ToolResult:
    """Students paid beyond the token: "1st EMI and above". Summary!D101 / C154."""
    metric = "first_emi"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked
    clauses = [NOT_FREE, PAST_TOKEN]
    value = _count(scope, *clauses)
    base = admissions.registration_count(scope)
    rate = pct(value, base)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(value)} students at {scope.describe()} have paid beyond the "
                 f"token (1st EMI and above) — {fmt_pct(rate)} of {fmt_int(base)} "
                 f"registrations."),
        values={"value": value, "base": base, "rate": rate, "scope": scope.describe()},
        provenance=provenance(
            metric, [TABLE_CURRENT], [*scope.clauses, *clauses], scope, row_count=value,
            notes=["the sheet's count does not exclude 'Less than Registration'"]),
    )


def emi_funnel(center: str | None = None, region: str | None = None,
               seniors_only: bool = False) -> ToolResult:
    """Registration → 1st EMI → 2nd → 3rd → fully paid. Summary!B154:L154.

    Each stage counts students who have moved beyond the previous milestone. The paid
    stages start from "1st EMI and above" (not token, not free) and, as in the sheet,
    do not apply the "Less than Registration" test. seniors_only is the "2 Year
    enrolled" block, Summary!B175.
    """
    metric = "emi_funnel"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    senior = [SENIOR] if seniors_only else []
    regs = _count(scope, *REGISTERED, *senior)                                    # B154
    paid = [NOT_FREE, PAST_TOKEN, *senior]
    emi1 = _count(scope, *paid)                                                   # C154
    emi2 = _count(scope, *paid, PAST_1ST_EMI)                                     # E154
    emi3 = _count(scope, *paid, PAST_1ST_EMI, PAST_2ND_EMI)                        # G154
    full = _count(scope, *paid, PAST_1ST_EMI, PAST_2ND_EMI, PAST_3RD_EMI)          # J154

    rows = [["Registrations", regs, None, None],
            ["1st EMI and above", emi1, _pctstr(pct(emi1, regs)), _pctstr(pct(emi1, regs))],
            ["2nd EMI and above", emi2, _pctstr(pct(emi2, emi1)), _pctstr(pct(emi2, emi1))],
            ["3rd EMI and above", emi3, _pctstr(pct(emi3, emi2)), _pctstr(pct(emi3, emi1))],
            ["Beyond 3rd EMI", full, _pctstr(pct(full, emi3)), _pctstr(pct(full, emi1))]]
    who = "students enrolled more than a year" if seniors_only else "students"
    return ToolResult(
        metric=metric,
        summary=(f"EMI funnel for {who} at {scope.describe()}: {fmt_int(regs)} "
                 f"registrations, {fmt_int(emi1)} past token "
                 f"({fmt_pct(pct(emi1, regs))}), {fmt_int(emi2)} past 1st EMI, "
                 f"{fmt_int(emi3)} past 2nd, {fmt_int(full)} past 3rd."),
        values={"value": emi2, "registrations": regs, "first_emi": emi1,
                "second_emi": emi2, "third_emi": emi3, "beyond_third": full,
                "seniors_only": seniors_only, "scope": scope.describe()},
        columns=["Stage", "Students", "% of previous stage", "% of 1st EMI"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Stage", y=["Students"],
                        title=f"EMI funnel — {scope.describe()}"),
        provenance=provenance(
            metric, [TABLE_CURRENT], paid, scope, row_count=emi1,
            notes=["paid stages do not exclude 'Less than Registration', as in the sheet",
                   "the % of 1st EMI column is the sheet's 'Ratio: Adm'"]),
    )


# ---------- fee collection (Working tab) ----------

def fee_collection(center: str | None = None, region: str | None = None) -> ToolResult:
    """Fees billed and collected, in crores. Working!C2 and its neighbours.

    Working!C2 sums `fees_amt` for active, non-free registrations; the sheet also tests
    ep_status <> "Admission Canceled", which can never match an ep_status value and so
    filters nothing. Collected is `fees_paid` over the same students.
    """
    metric = "fee_collection"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    clauses = [*scope.clauses, *REGISTERED, ACTIVE]
    billed = sum_column(TABLE_CURRENT, "fees_amt", clauses, scope.params)
    collected = sum_column(TABLE_CURRENT, "fees_paid", clauses, scope.params)
    students = count_rows(TABLE_CURRENT, clauses, scope.params)
    rate = pct(collected, billed)
    return ToolResult(
        metric=metric,
        summary=(f"{scope.describe()}: {billed / _CRORE:.2f} crore billed and "
                 f"{collected / _CRORE:.2f} crore collected across {fmt_int(students)} "
                 f"active registrations ({fmt_pct(rate)} collected)."),
        values={"value": round(collected / _CRORE, 2),
                "billed_crores": round(billed / _CRORE, 2),
                "collected_crores": round(collected / _CRORE, 2),
                "collection_pct": rate, "students": students, "scope": scope.describe()},
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=students,
                              notes=["billed = sum of fees_amt; collected = sum of "
                                     "fees_paid"]),
    )


# ---------- discounts (Discount tab) ----------

# Discount!C1:M1 — concession categories, matched on constypename with wildcards.
_DISCOUNT_CATEGORIES = [
    ("Early bird", "%early%"), ("RBH", "%rbh%"), ("RAH", "%rah%"), ("NSAT", "%nsat%"),
    ("Retention", "%retention%"), ("All heads", "%all heads%"), ("CH", "%ch%"),
    ("SAT", "%sat%"), ("Har Ghar Shiksha", "har_ghar_shiksha"), ("EBD", "%ebd%"),
]

# Discount!B24:M24 — discount-percentage buckets.
_DISCOUNT_BUCKETS = [("0%", "pct_discount = 0"),
                     ("0–10%", "pct_discount > 0 AND pct_discount <= 10"),
                     ("10–20%", "pct_discount > 10 AND pct_discount <= 20"),
                     ("20–30%", "pct_discount > 20 AND pct_discount <= 30"),
                     ("30–40%", "pct_discount > 30 AND pct_discount <= 40"),
                     ("40–50%", "pct_discount > 40 AND pct_discount <= 50"),
                     ("50–60%", "pct_discount > 50 AND pct_discount <= 60"),
                     ("60–70%", "pct_discount > 60 AND pct_discount <= 70"),
                     ("70–80%", "pct_discount > 70 AND pct_discount <= 80"),
                     ("80–90%", "pct_discount > 80 AND pct_discount <= 90"),
                     ("90–100%", "pct_discount > 90 AND pct_discount <= 100"),
                     ("Over 100%", "pct_discount > 100")]


def discount_mix(center: str | None = None, region: str | None = None,
                 by: str = "category") -> ToolResult:
    """Registrations by concession category or discount band. Discount tab.

    The Discount tab counts registrations without the free-admission test (B2), unlike
    Summary; that is reproduced. "CH" and "SAT" are substring matches in the sheet and
    also catch names that merely contain those letters (e.g. "NSAT" contains "SAT").
    """
    metric = "discount_mix"
    scope, blocked = _scoped(metric, center, region)
    if blocked:
        return blocked

    from .filters import NOT_LESS
    base_clauses = [*scope.clauses, NOT_LESS]
    base = count_rows(TABLE_CURRENT, base_clauses, scope.params)
    average = avg_column(TABLE_CURRENT, "pct_discount", [*scope.clauses, *REGISTERED],
                         scope.params)

    if (by or "category").lower().startswith("band"):
        label_col = "Discount band"
        rows = [[label, count_rows(TABLE_CURRENT, [*base_clauses, clause], scope.params)]
                for label, clause in _DISCOUNT_BUCKETS]
    else:
        label_col = "Concession"
        rows = [[label, count_rows(TABLE_CURRENT,
                                   [*base_clauses, "COALESCE(constypename, '') ILIKE ?"],
                                   [*scope.params, pattern])]
                for label, pattern in _DISCOUNT_CATEGORIES]
        rows.append(["No discount applied", count_rows(
            TABLE_CURRENT, [*base_clauses, "COALESCE(constypename, '') = ''"],
            scope.params)])
    for row in rows:
        row.append(_pctstr(pct(row[1], base)))
    top = max(rows, key=lambda r: r[1])
    return ToolResult(
        metric=metric,
        summary=(f"Average discount at {scope.describe()} is "
                 f"{'n/a' if average is None else f'{average:.1f}%'} across "
                 f"{fmt_int(base)} registrations; the most common "
                 f"{label_col.lower()} is {top[0]} ({fmt_int(top[1])})."),
        values={"value": None if average is None else round(average, 2),
                "avg_discount_percent": None if average is None else round(average, 2),
                "registrations": base, "scope": scope.describe()},
        columns=[label_col, "Registrations", "% of registrations"],
        rows=rows,
        chart=ChartSpec(kind="bar", x=label_col, y=["Registrations"],
                        title=f"{label_col} mix — {scope.describe()}"),
        provenance=provenance(
            metric, [TABLE_CURRENT], [NOT_LESS], scope, row_count=base,
            notes=["categories overlap: a concession name can match more than one",
                   "counts include free admissions, as the Discount tab does"]),
    )


# ---------- one-call summary ----------

def finance_summary(center: str | None = None, region: str | None = None) -> ToolResult:
    """Every finance headline for one scope, in a single call."""
    metric = "finance_summary"
    registrations = admissions.fresh_registrations(center=center, region=region)
    if not registrations.ok:
        return registrations

    modes = payment_modes(center=center, region=region)
    funnel = emi_funnel(center=center, region=region)
    elig = eligibility(center=center, region=region)
    fees = fee_collection(center=center, region=region)

    base = registrations.values.get("value")
    scope_label = registrations.values.get("scope")
    rows: list[list[object]] = [
        ["Registrations", base, None],
        ["1st EMI and above", funnel.values.get("first_emi"),
         _pctstr(pct(funnel.values.get("first_emi"), base))],
        ["2nd EMI and above", funnel.values.get("second_emi"),
         _pctstr(pct(funnel.values.get("second_emi"), funnel.values.get("first_emi")))],
        ["Auto-pay (ENACH / FlexiPay)", modes.values.get("autopay"),
         _pctstr(pct(modes.values.get("autopay"), base))],
        ["Loan", modes.values.get("loan"), _pctstr(pct(modes.values.get("loan"), base))],
        ["Lump sum", modes.values.get("lumpsum"),
         _pctstr(pct(modes.values.get("lumpsum"), base))],
        ["Eligible", elig.values.get("eligible"),
         _pctstr(elig.values.get("eligible_pct"))],
        ["Collected (crore)", fees.values.get("collected_crores"),
         _pctstr(fees.values.get("collection_pct"))],
    ]
    return ToolResult(
        metric=metric,
        summary=f"Finance summary for {scope_label}.",
        values={"registrations": base,
                "first_emi": funnel.values.get("first_emi"),
                "autopay": modes.values.get("autopay"),
                "loan": modes.values.get("loan"),
                "eligible": elig.values.get("eligible"),
                "scope": scope_label},
        columns=["Measure", "Students", "Rate"],
        rows=rows,
        provenance=registrations.provenance,
    )


def _pctstr(value: float | None) -> str | None:
    return None if value is None else f"{value * 100:.1f}%"
