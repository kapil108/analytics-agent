"""Registration and admission metrics from the Summary, BH INPUT, Stream_Wise_Data,
comparison and walk-in sections of the workbook.

Two counts underpin everything, and the workbook keeps them apart:

- a **registration** is any non-free student whose enrollment status is not
  "Less than Registration" (Summary!C2);
- an **admission** is a non-free student whose enrollment status is "Admission"
  (Summary!F2).

Cell references are to the AY27 workbook. Where a formula matches on center only, the
scope filter still pins the region too; center-to-region is one-to-one, so the count is
identical.
"""
from __future__ import annotations

import datetime as dt
from typing import Callable

from . import series
from ..core.config import settings
from ..core.database import scalar
from ..data.reference_date import (dod_dates, month_offset, month_starts, next_month,
                                   reference_date)
from ..data.schema import (CLASSWISE_TOKENS, CURRENT_AY, LAST_AY, STREAMS, TABLE_CURRENT,
                           TABLE_LAST, TABLE_MONTHLY_TARGETS, TABLE_REREG,
                           TABLE_WALKINS)
from .filters import (ADMITTED, ARPU_CHECKED, FINANCED, FRESH_SCHEME,
                      FRESH_SCHEME_SUFFIX, NOT_FREE, PAID_OVER_3499, REGISTERED,
                      ClassFilter, Scope, resolve_classes, resolve_scope)
from .query import (avg_column, count_rows, fmt_int, fmt_pct, pct, provenance, require,
                    select_rows, target_lookup)
from .result import ChartSpec, ToolResult

_ADMISSION = [ADMITTED, NOT_FREE]


def registration_count(scope: Scope, before: dt.date | None = None) -> int:
    """The registration count every rate in the workbook divides by. Summary!C2."""
    clauses = [*scope.clauses, *REGISTERED]
    params = [*scope.params]
    if before is not None:
        clauses.append("joining_date < ?")
        params.append(before)
    return count_rows(TABLE_CURRENT, clauses, params)


# More than a handful of series makes a chart unreadable, and each one is a full query.
COMPARE_MAX = 5


def compare_series(metric: str, terms: list[str],
                   build: Callable[[str], ToolResult]) -> ToolResult:
    """Run one series query per scope and pivot the results into a single chart.

    `build` is the same single-scope function the caller would otherwise have run, so a
    compared series and a standalone one are computed by identical code and cannot
    disagree.

    A term that will not resolve declines the whole call with that term's own reason.
    Dropping it instead would answer a two-scope question with one scope and no warning,
    which reads as a complete answer.
    """
    wanted = list(dict.fromkeys(t.strip() for t in terms if t and t.strip()))
    if len(wanted) < 2:
        return ToolResult.needs_clarification(
            metric, "A comparison needs at least two different centers, cities or "
                    "regions. Name the ones to compare.")
    if len(wanted) > COMPARE_MAX:
        return ToolResult.unavailable(
            metric, f"comparing more than {COMPARE_MAX} scopes at once produces an "
                    f"unreadable chart; ask for the top few, or for a ranked table")

    results: list[ToolResult] = []
    for term in wanted:
        result = build(term)
        if not result.ok:
            return result
        results.append(result)

    merged = series.merge(results)
    if merged is None:
        return ToolResult.unavailable(
            metric, f"the {metric} series for {', '.join(wanted)} could not be lined up "
                    f"on a shared axis")
    return merged


def _scoped(metric: str, center: str | None, region: str | None,
            exclude: str | None = None, classes: list[str] | None = None,
            tables: tuple[str, ...] = (TABLE_CURRENT,),
            ) -> tuple[Scope, ClassFilter, ToolResult | None]:
    """Resolve the scope and class filter together, or return the decline that blocks."""
    blocked = require(metric, *tables)
    if blocked:
        return Scope(), ClassFilter(), blocked
    scope = resolve_scope(center, region, exclude)
    if not scope.ok:
        return scope, ClassFilter(), ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)
    selected = resolve_classes(classes)
    if not selected.ok:
        return scope, selected, ToolResult.needs_clarification(
            metric, selected.clarification or "",
            [label for label, _ in CLASSWISE_TOKENS])
    return scope, selected, None


def _class_note(selected: ClassFilter) -> list[str]:
    """Provenance note naming the classes counted, when they were narrowed."""
    return [f"classes {selected.label}"] if selected.requested else []


def _scope_label(scope: Scope, selected: ClassFilter) -> str:
    """Scope description including any class narrowing, for summaries and chart titles."""
    if selected.requested:
        return f"{scope.describe()} ({selected.label})"
    return scope.describe()


# ---------- headline counts ----------

def fresh_registrations(center: str | None = None, region: str | None = None,
                        before: dt.date | None = None, exclude: str | None = None,
                        classes: list[str] | None = None) -> ToolResult:
    """Registrations this academic year, against the YTD target. Summary!B2:D2."""
    metric = "fresh_registrations"
    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    clauses = [*scope.clauses, *selected.clauses, *REGISTERED]
    params = [*scope.params, *selected.params]
    if before is not None:
        clauses.append("joining_date < ?")
        params.append(before)
    value = count_rows(TABLE_CURRENT, clauses, params)

    # A target covers every class, so it cannot be compared with a filtered count.
    target = None if selected.requested else target_lookup("reg_target", scope)
    achieved = pct(value, target)  # D2 = IFERROR(C2/B2, 0)

    label = _scope_label(scope, selected)
    summary = f"{fmt_int(value)} {CURRENT_AY} registrations for {label}"
    if target:
        summary += (f" against a YTD registration target of {fmt_int(target)} "
                    f"({fmt_pct(achieved)} achieved)")
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "target": target, "achieved_pct": achieved,
                "scope": label},
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=value,
                              notes=_class_note(selected)),
    )


def admissions_done(center: str | None = None, region: str | None = None,
                    exclude: str | None = None,
                    classes: list[str] | None = None) -> ToolResult:
    """Admissions (enrollment status 'Admission'), against target. Summary!E2:G2."""
    metric = "admissions_done"
    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    clauses = [*scope.clauses, *selected.clauses, *_ADMISSION]
    params = [*scope.params, *selected.params]
    value = count_rows(TABLE_CURRENT, clauses, params)
    registrations = count_rows(TABLE_CURRENT,
                               [*scope.clauses, *selected.clauses, *REGISTERED], params)

    target = None if selected.requested else target_lookup("adm_target", scope)
    achieved = pct(value, target)                 # G2 = IFERROR(F2/E2, 0)
    conversion = pct(value, registrations)

    label = _scope_label(scope, selected)
    summary = f"{fmt_int(value)} admissions for {label}"
    if target:
        summary += (f" against an admission target of {fmt_int(target)} "
                    f"({fmt_pct(achieved)} achieved)")
    summary += (f"; {fmt_pct(conversion)} of {fmt_int(registrations)} registrations "
                f"have converted to admission")
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "target": target, "achieved_pct": achieved,
                "registrations": registrations, "conversion_pct": conversion,
                "scope": label},
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=value,
                              notes=_class_note(selected)),
    )


# ---------- this month (BH INPUT) ----------

def monthly_registrations(center: str | None = None, region: str | None = None,
                          months_back: int = 0, exclude: str | None = None,
                          classes: list[str] | None = None) -> ToolResult:
    """Registrations in one month, against the month's target. BH INPUT!C2:F2.

    months_back=0 is the reference month, 1 the month before it. Only the current month
    has a target: BH INPUT holds the month of TODAY()-1, which is the reference date.
    """
    metric = "monthly_registrations"
    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    ref = reference_date()
    start, end = month_offset(ref, months_back)
    clauses = [*scope.clauses, *selected.clauses, *REGISTERED,
               "joining_date >= ?", "joining_date < ?"]
    params = [*scope.params, *selected.params, start, end]
    value = count_rows(TABLE_CURRENT, clauses, params)

    comparable = months_back == 0 and not selected.requested
    target = target_lookup("monthly_target", scope) if comparable else None
    notes = []
    set_for = _monthly_target_month()
    if target is not None and set_for and set_for != start.strftime("%B"):
        # The sheet still holds last month's target; scoring against it would mislead.
        notes.append(f"BH INPUT's target is for {set_for}, so {start:%B} has no target yet")
        target = None
    achieved = pct(value, target)
    pending = max(target - value, 0) if target is not None else None     # E2 = MAX(C2-D2,0)
    # F2 = ROUND((C2-D2) / (EOMONTH(TODAY(),0)+1-TODAY()), 0). The sheet's TODAY() is
    # the day after the reference date, so the days left count from there.
    days_left = (end - (ref + dt.timedelta(days=1))).days if months_back == 0 else 0
    # Clamped at 0: past the target, "needed per day" is zero, not negative.
    drr = (max(_round_half_up((target - value) / days_left), 0)
           if target is not None and days_left > 0 else None)

    label = _scope_label(scope, selected)
    month_name = start.strftime("%B %Y")
    summary = f"{fmt_int(value)} registrations in {month_name} for {label}"
    if target:
        summary += (f" against a monthly target of {fmt_int(target)} "
                    f"({fmt_pct(achieved)} achieved, {fmt_int(pending)} still needed")
        if drr is not None and days_left > 0:
            days = "day" if days_left == 1 else "days"
            summary += f", {fmt_int(drr)} a day over the {days_left} {days} left"
        summary += ")"
    elif notes:
        summary += f" ({notes[0]})"
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "target": target, "achieved_pct": achieved,
                "pending": pending, "daily_run_rate": drr, "days_left": days_left,
                "month": month_name, "scope": label},
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=value,
                              ref=ref,
                              notes=[f"month window {start} to {end}", *notes,
                                     *_class_note(selected)]),
    )


def _monthly_target_month() -> str | None:
    """Which month BH INPUT's target column is for, when the load recorded it."""
    from ..core.database import table_columns
    from ..data import availability
    if (not availability.is_available(TABLE_MONTHLY_TARGETS)
            or "target_month" not in table_columns(TABLE_MONTHLY_TARGETS)):
        return None
    value = scalar(f"SELECT MAX(target_month) FROM {TABLE_MONTHLY_TARGETS}")
    return str(value) if value else None


def _round_half_up(x: float) -> int:
    """ROUND(x, 0) as Sheets does it: halves go away from zero (2.5 -> 3, not 2)."""
    from decimal import ROUND_HALF_UP, Decimal
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pending_registrations(center: str | None = None, region: str | None = None,
                          exclude: str | None = None) -> ToolResult:
    """Gap to this month's registration target, and the daily run rate. BH INPUT!E2:F2."""
    monthly = monthly_registrations(center=center, region=region, exclude=exclude)
    if not monthly.ok:
        return monthly
    target = monthly.values.get("target")
    if target is None:
        return ToolResult.unavailable(
            "pending_registrations",
            "this month's targets (BH INPUT) are not loaded for this scope, so the gap to "
            "target cannot be computed")
    pending = monthly.values.get("pending") or 0
    drr = monthly.values.get("daily_run_rate")
    summary = (f"{fmt_int(pending)} registrations still needed for "
               f"{monthly.values.get('scope')} in {monthly.values.get('month')}")
    if pending and drr is not None:
        summary += (f" — {fmt_int(max(drr, 0))} a day over the "
                    f"{monthly.values.get('days_left')} days left")
    elif not pending:
        summary = (f"{monthly.values.get('scope')} has met its "
                   f"{monthly.values.get('month')} target")
    return ToolResult(
        metric="pending_registrations",
        summary=summary + ".",
        values={"value": pending, "target": target,
                "achieved": monthly.values.get("value"), "daily_run_rate": drr,
                "scope": monthly.values.get("scope")},
        provenance=monthly.provenance,
    )


# ---------- series ----------

def dod_registrations(center: str | None = None, region: str | None = None,
                      days: int = 20, exclude: str | None = None,
                      classes: list[str] | None = None,
                      compare: list[str] | None = None) -> ToolResult:
    """Day-on-day registrations, newest last. Summary!G24 onwards / BH INPUT!G2:N2."""
    metric = "dod_registrations"
    if compare:
        return compare_series(metric, compare, lambda term: dod_registrations(
            center=term, days=days, classes=classes))

    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    ref = reference_date()
    calendar = dod_dates(ref, days=max(1, min(days, 90)))
    oldest, newest = calendar[-1], calendar[0]

    clauses = [*scope.clauses, *selected.clauses, *REGISTERED,
               "joining_date >= ?", "joining_date <= ?"]
    params = [*scope.params, *selected.params, oldest, newest]
    counts = {
        r[0]: int(r[1])
        for r in select_rows(TABLE_CURRENT, "joining_date, COUNT(*)", clauses, params,
                             group_by="joining_date")
    }

    rows = [[d.isoformat(), counts.get(d, 0)] for d in calendar]
    total = sum(r[1] for r in rows)
    label = _scope_label(scope, selected)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total)} registrations over the last {len(calendar)} days "
                 f"for {label}, latest day {newest.isoformat()} "
                 f"with {counts.get(newest, 0)}."),
        values={"value": total, "days": len(calendar), "latest_date": newest.isoformat(),
                "latest_count": counts.get(newest, 0), "scope": label},
        columns=["Date", "Registrations"],
        # Oldest-first so the line reads left to right.
        rows=list(reversed(rows)),
        chart=ChartSpec(kind="line", x="Date", y=["Registrations"],
                        title=f"Daily registrations — {label}"),
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=total,
                              ref=ref,
                              notes=[f"{oldest} to {newest}", *_class_note(selected)]),
    )


def monthly_trend(center: str | None = None, region: str | None = None,
                  months: int = 12, exclude: str | None = None,
                  classes: list[str] | None = None,
                  compare: list[str] | None = None) -> ToolResult:
    """Month-by-month registrations. Summary!B49:N49."""
    metric = "monthly_trend"
    if compare:
        return compare_series(metric, compare, lambda term: monthly_trend(
            center=term, months=months, classes=classes))

    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    ref = reference_date()
    starts = _season_months(ref, months)
    window_start, window_end = starts[0], next_month(starts[-1])

    clauses = [*scope.clauses, *selected.clauses, *REGISTERED,
               "joining_date >= ?", "joining_date < ?"]
    params = [*scope.params, *selected.params, window_start, window_end]
    counts = _counts_by_month(TABLE_CURRENT, clauses, params)

    rows = [[s.strftime("%b %Y"), counts.get(s, 0)] for s in starts]
    total = sum(r[1] for r in rows)
    label = _scope_label(scope, selected)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total)} registrations across {len(starts)} month{'s' if len(starts) != 1 else ''} for "
                 f"{label}, ending {starts[-1].strftime('%B %Y')}."),
        values={"value": total, "months": len(starts), "scope": label},
        columns=["Month", "Registrations"],
        rows=rows,
        chart=ChartSpec(kind="line", x="Month", y=["Registrations"],
                        title=f"Monthly registrations — {label}"),
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=total,
                              ref=ref, notes=_class_note(selected)),
    )


def conversion_trend(center: str | None = None, region: str | None = None,
                     months: int = 12, exclude: str | None = None,
                     classes: list[str] | None = None) -> ToolResult:
    """Registrations, admissions and conversion per month. Summary!B75:E75 onwards."""
    metric = "conversion_trend"
    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    ref = reference_date()
    starts = _season_months(ref, months)
    window = ["joining_date >= ?", "joining_date < ?"]
    bounds = [starts[0], next_month(starts[-1])]
    base = [*scope.clauses, *selected.clauses]
    params = [*scope.params, *selected.params, *bounds]
    regs = _counts_by_month(TABLE_CURRENT, [*base, *REGISTERED, *window], params)
    adms = _counts_by_month(TABLE_CURRENT, [*base, *_ADMISSION, *window], params)

    rows = []
    for s in starts:
        r, a = regs.get(s, 0), adms.get(s, 0)
        conv = pct(a, r)
        rows.append([s.strftime("%b %Y"), r, a, r - a,
                     None if conv is None else round(conv * 100, 1)])
    total_r = sum(r[1] for r in rows)
    total_a = sum(r[2] for r in rows)
    label = _scope_label(scope, selected)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total_a)} of {fmt_int(total_r)} registrations for {label} "
                 f"have converted to admission ({fmt_pct(pct(total_a, total_r))}) "
                 f"across {len(starts)} month{'s' if len(starts) != 1 else ''}."),
        values={"value": pct(total_a, total_r), "registrations": total_r,
                "admissions": total_a, "scope": label},
        columns=["Month", "Registrations", "Admissions", "Not yet admitted",
                 "Conversion %"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Month", y=["Registrations", "Admissions"],
                        title=f"Registrations vs admissions — {label}"),
        provenance=provenance(metric, [TABLE_CURRENT], [*REGISTERED], scope,
                              row_count=total_r, ref=ref, notes=_class_note(selected)),
    )


def _season_months(ref: dt.date, months: int) -> list[dt.date]:
    """Month starts up to the reference month, never earlier than the season start.

    A twelve-month window would otherwise open with months before the academic year's
    first admission, which read as a run of zeros rather than "not started yet".
    """
    starts = month_starts(ref, months=max(1, min(months, 36)))
    season = season_start()
    trimmed = [s for s in starts if s >= season.replace(day=1)]
    return trimmed or starts[-1:]


def season_start() -> dt.date:
    """The academic year's first month: September of the previous calendar year.

    The comparison tab's first row is 1 September 2026 for AY27.
    """
    return dt.date(settings.academic_year - 1, 9, 1)


def _counts_by_month(table: str, clauses: list[str], params: list) -> dict[dt.date, int]:
    return {
        (r[0].date() if isinstance(r[0], dt.datetime) else r[0]): int(r[1])
        for r in select_rows(table, "date_trunc('month', joining_date), COUNT(*)",
                             clauses, params, group_by="1")
    }


# ---------- mix ----------

def classwise_breakdown(center: str | None = None, region: str | None = None,
                        classes: list[str] | None = None,
                        exclude: str | None = None,
                        compare: list[str] | None = None,
                        chart_kind: str | None = None,
                        fresh_only: bool = False) -> ToolResult:
    """Registrations per class. Summary!B235:K235; fresh_only is Summary!B256.

    Matches the nine class columns exactly, as COUNTIFS does, so courses outside them
    (e.g. "NEET Crash Course") are not counted and the total can sit below the
    registration total. fresh_only drops retention schemes ("- R" in the scheme name).
    """
    metric = "classwise_breakdown"
    if compare:
        return compare_series(metric, compare, lambda term: classwise_breakdown(
            center=term, classes=classes, chart_kind=chart_kind, fresh_only=fresh_only))

    scope, selected, blocked = _scoped(metric, center, region, exclude, classes)
    if blocked:
        return blocked

    tokens = selected.tokens
    clauses = [*scope.clauses, *REGISTERED, *([FRESH_SCHEME] if fresh_only else [])]
    params = [*scope.params]
    select = ", ".join(
        "SUM(CASE WHEN lower(class_course) = ? THEN 1 ELSE 0 END)" for _ in tokens)
    class_params = [token.lower() for _, token in tokens]
    result = select_rows(TABLE_CURRENT, select, clauses, [*class_params, *params])

    counts = [int(v or 0) for v in (result[0] if result else [0] * len(tokens))]
    rows = [[label, count] for (label, _), count in zip(tokens, counts)]
    total = sum(counts)
    top = max(rows, key=lambda r: r[1]) if rows else ["n/a", 0]

    class_note = (f"{len(tokens)} selected classes" if selected.requested
                  else "the nine class columns")
    kind_word = "fresh registrations" if fresh_only else "registrations"
    kind = "pie" if (chart_kind and chart_kind.lower() == "pie") else "bar"
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total)} {kind_word} across {class_note} for "
                 f"{scope.describe()}; largest is {top[0]} with {fmt_int(top[1])}."),
        values={"value": total, "largest_class": top[0], "largest_count": top[1],
                "fresh_only": fresh_only, "scope": scope.describe()},
        columns=["Class", "Registrations"],
        rows=rows,
        chart=ChartSpec(kind=kind, x="Class", y=["Registrations"],
                        title=f"Class-wise {kind_word} — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope, row_count=total,
                              notes=[class_note]),
    )


def stream_breakdown(center: str | None = None, region: str | None = None,
                     exclude: str | None = None) -> ToolResult:
    """Per stream: registrations, admissions, discount, loan/ENACH and ARPU.

    Stream_Wise_Data!B4:U4. ARPU reads the `arpu` column (AU in AY27), as that tab does.
    """
    metric = "stream_breakdown"
    scope, _, blocked = _scoped(metric, center, region, exclude)
    if blocked:
        return blocked

    rows: list[list[object]] = []
    for stream in STREAMS:
        base = [*scope.clauses, "lower(stream) = ?"]
        params = [*scope.params, stream.lower()]
        regs = count_rows(TABLE_CURRENT, [*base, *REGISTERED], params)
        adms = count_rows(TABLE_CURRENT, [*base, *_ADMISSION], params)
        discount = avg_column(TABLE_CURRENT, "pct_discount", [*base, *REGISTERED], params)
        financed = count_rows(TABLE_CURRENT, [*base, *REGISTERED, FINANCED], params)
        arpu = avg_column(TABLE_CURRENT, "arpu", [*base, *REGISTERED, ARPU_CHECKED],
                          params)
        rows.append([stream, regs, adms,
                     None if discount is None else round(discount, 1),
                     financed, None if arpu is None else round(arpu)])

    total = sum(int(r[1]) for r in rows)
    if not total:
        return ToolResult.unavailable(metric, f"no registrations for {scope.describe()}")
    top = max(rows, key=lambda r: int(r[1]))
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total)} registrations across {len(STREAMS)} streams for "
                 f"{scope.describe()}; largest is {top[0]} with {fmt_int(top[1])}."),
        values={"value": total, "largest_stream": top[0], "scope": scope.describe()},
        columns=["Stream", "Registrations", "Admissions", "Avg discount %",
                 "Loan/ENACH", "ARPU"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Stream", y=["Registrations", "Admissions"],
                        title=f"Stream-wise registrations — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], [*REGISTERED], scope,
                              row_count=total,
                              notes=["ARPU averages ARPU-validated registrations"]),
    )


# ---------- year on year (comparison tab) ----------

_YEAR = dt.timedelta(days=365)   # comparison!B10 = A10-365


def yoy_comparison(center: str | None = None, region: str | None = None,
                   exclude: str | None = None) -> ToolResult:
    """This season so far against the same dates last year. comparison!D8:P8.

    Fresh: registrations on non-retention schemes ("- R" suffix excluded), this year
    from the current dump and last year from last year's dump, matched date for date
    with a 365-day offset. Re-registration: last year's "- R" registrations against
    this year's Reregistration tab. Total: all of last year against fresh plus
    re-registrations this year.
    """
    metric = "yoy_comparison"
    scope, _, blocked = _scoped(metric, center, region, exclude,
                                tables=(TABLE_CURRENT, TABLE_LAST))
    if blocked:
        return blocked

    ref = reference_date()
    ty_start, ly_start = season_start(), season_start() - _YEAR
    ly_end = ref - _YEAR
    months = _season_months(ref, 12)

    ty_window = ["joining_date >= ?", "joining_date <= ?"]
    ty_params = [*scope.params, ty_start, ref]
    ly_params = [*scope.params, ly_start, ly_end]

    ty_fresh = _counts_by_month(
        TABLE_CURRENT, [*scope.clauses, *REGISTERED, FRESH_SCHEME_SUFFIX, *ty_window],
        ty_params)
    ly_fresh = _counts_by_month(
        TABLE_LAST, [*scope.clauses, *REGISTERED, FRESH_SCHEME_SUFFIX, *ty_window],
        ly_params)
    ly_rereg = _counts_by_month(
        TABLE_LAST, [*scope.clauses, *REGISTERED,
                     "COALESCE(newscheme, '') ILIKE '%- r'", *ty_window], ly_params)
    ly_all = _counts_by_month(TABLE_LAST, [*scope.clauses, *REGISTERED, *ty_window],
                              ly_params)
    # comparison!J10 (the Reregistration tab). The sheet's October block alone (J41)
    # counts AY "- R" schemes instead — a copy error we do not reproduce.
    ty_rereg = _rereg_by_month(scope, ty_start, ref)

    def shift(counts: dict[dt.date, int]) -> dict[dt.date, int]:
        """Re-key last year's months onto this year's, for side-by-side rows."""
        return {m.replace(year=m.year + 1): v for m, v in counts.items()}

    ly_fresh, ly_rereg, ly_all = shift(ly_fresh), shift(ly_rereg), shift(ly_all)

    rows = []
    for m in months:
        lf, tf = ly_fresh.get(m, 0), ty_fresh.get(m, 0)
        lr = ly_rereg.get(m, 0)
        tr = ty_rereg.get(m, 0) if ty_rereg is not None else None
        la = ly_all.get(m, 0)
        ta = tf + (tr or 0)
        rows.append([m.strftime("%b %Y"), lf, tf, _growth(lf, tf), lr, tr,
                     _growth(lr, tr) if tr is not None else None, la, ta,
                     _growth(la, ta)])

    tot = [sum((r[i] or 0) for r in rows) for i in (1, 2, 4, 5, 7, 8)]
    lf, tf, lr, tr, la, ta = tot
    fresh_growth, total_growth = _growth(lf, tf), _growth(la, ta)
    rows.append(["Total", lf, tf, fresh_growth, lr,
                 tr if ty_rereg is not None else None,
                 _growth(lr, tr) if ty_rereg is not None else None, la, ta, total_growth])

    notes = [f"this year {ty_start} to {ref}; last year {ly_start} to {ly_end}"]
    if ty_rereg is None:
        notes.append("the Reregistration tab is not loaded, so this year's "
                     "re-registrations are missing from the total")
    summary = (f"Fresh registrations for {scope.describe()}: {fmt_int(tf)} this season "
               f"against {fmt_int(lf)} by the same date last year "
               f"({_growth_text(fresh_growth)}). Including re-registrations: "
               f"{fmt_int(ta)} against {fmt_int(la)} ({_growth_text(total_growth)}).")
    return ToolResult(
        metric=metric,
        summary=summary,
        values={"value": tf, "last_year": lf, "growth_pct": fresh_growth,
                "total_this_year": ta, "total_last_year": la,
                "total_growth_pct": total_growth, "scope": scope.describe()},
        columns=["Month", f"Fresh {LAST_AY}", f"Fresh {CURRENT_AY}", "Fresh growth %",
                 f"Re-reg {LAST_AY}", f"Re-reg {CURRENT_AY}", "Re-reg growth %",
                 f"Total {LAST_AY}", f"Total {CURRENT_AY}", "Total growth %"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Month",
                        y=[f"Fresh {LAST_AY}", f"Fresh {CURRENT_AY}"],
                        title=f"Fresh registrations, {CURRENT_AY} vs {LAST_AY} — "
                              f"{scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT, TABLE_LAST, TABLE_REREG],
                              [*REGISTERED, FRESH_SCHEME_SUFFIX], scope, row_count=tf,
                              ref=ref, notes=notes),
    )


def _rereg_by_month(scope: Scope, start: dt.date, end: dt.date) -> dict[dt.date, int] | None:
    """Re-registrations by month from the Reregistration tab. comparison!J10.

    The tab's own `center` is last year's; `new_center` is where the student re-joined,
    which is the center this year's numbers belong to.
    """
    from ..data import availability
    if not availability.is_available(TABLE_REREG):
        return None
    clauses = ["COALESCE(new_regno, '') <> ''", "new_jd >= ?", "new_jd <= ?"]
    params: list[object] = [start, end]
    if scope.centers:
        placeholders = ", ".join("?" for _ in scope.centers)
        clauses.append(f"COALESCE(new_center, center) IN ({placeholders})")
        params.extend(scope.centers)
    rows = select_rows(TABLE_REREG, "date_trunc('month', new_jd), COUNT(*)", clauses,
                       params, group_by="1")
    return {(r[0].date() if isinstance(r[0], dt.datetime) else r[0]): int(r[1])
            for r in rows}


def _growth(last: float | None, this: float | None) -> float | None:
    """comparison!F10 = IFERROR((E10-D10)/D10, 0), as a percentage."""
    if not last or this is None:
        return None
    return round((this - last) / last * 100, 1)


def _growth_text(growth: float | None) -> str:
    if growth is None:
        return "no comparable base last year"
    return f"{'+' if growth >= 0 else ''}{growth}%"


# ---------- walk-ins (Summary row 128) ----------

def walkin_conversion(center: str | None = None, region: str | None = None,
                      start: dt.date | None = None,
                      end: dt.date | None = None) -> ToolResult:
    """Walk-in enquiries converted to registration, per center. Summary!B128:D128.

    Walk-ins are distinct enquiry numbers in the period PLUS the period's paying
    registrations, exactly as B128 adds C128 to its COUNTUNIQUEIFS; conversion is
    registrations over that total. A registration here also needs more than ₹3,499
    paid (C128), unlike the headline registration count.
    """
    metric = "walkin_conversion"
    blocked = require(metric, TABLE_CURRENT, TABLE_WALKINS)
    if blocked:
        return blocked
    scope = resolve_scope(center, region)
    if not scope.ok:
        return ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)

    ref = reference_date()
    start = start or ref.replace(day=1)
    end = end or ref
    if start > end:
        return ToolResult.needs_clarification(
            metric, f"The start date {start} is after the end date {end}.")

    walkins = {r[0]: int(r[1]) for r in select_rows(
        TABLE_WALKINS, "center, COUNT(DISTINCT enquiry_number)",
        [*scope.clauses, "enquiry_date >= ?", "enquiry_date <= ?"],
        [*scope.params, start, end], group_by="center")}
    reg_clauses = [*scope.clauses, *REGISTERED, "joining_date >= ?", "joining_date <= ?",
                   PAID_OVER_3499]
    regs = {r[0]: int(r[1]) for r in select_rows(
        TABLE_CURRENT, "center, COUNT(*)", reg_clauses, [*scope.params, start, end],
        group_by="center")}

    rows = []
    for name in sorted(set(walkins) | set(regs)):
        r = regs.get(name, 0)
        w = walkins.get(name, 0) + r
        conv = pct(r, w)
        rows.append([name, w, r, None if conv is None else round(conv * 100, 1)])
    if not rows:
        return ToolResult.unavailable(
            metric, f"no walk-ins or registrations for {scope.describe()} between "
                    f"{start} and {end}")
    rows.sort(key=lambda row: -(row[3] or 0))
    total_w = sum(r[1] for r in rows)
    total_r = sum(r[2] for r in rows)
    rate = pct(total_r, total_w)
    return ToolResult(
        metric=metric,
        summary=(f"{fmt_int(total_r)} of {fmt_int(total_w)} walk-ins at "
                 f"{scope.describe()} converted to registration between {start} and "
                 f"{end} ({fmt_pct(rate)})."),
        values={"value": rate, "walkins": total_w, "registrations": total_r,
                "start": start.isoformat(), "end": end.isoformat(),
                "scope": scope.describe()},
        columns=["Center", "Walk-ins", "Registrations", "Conversion %"],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Center", y=["Conversion %"],
                        title=f"Walk-in conversion, {start} to {end}"),
        provenance=provenance(
            metric, [TABLE_WALKINS, TABLE_CURRENT], reg_clauses, scope, row_count=total_w,
            ref=ref, notes=["walk-ins = distinct enquiries + registrations (Summary!B128)"]),
    )


# ---------- one-call summary ----------

def admissions_summary(center: str | None = None, region: str | None = None,
                       exclude: str | None = None) -> ToolResult:
    """Registration, admission, monthly and class-mix headlines in one call."""
    metric = "admissions_summary"
    total = fresh_registrations(center=center, region=region, exclude=exclude)
    if not total.ok:
        return total
    adm = admissions_done(center=center, region=region, exclude=exclude)
    monthly = monthly_registrations(center=center, region=region, exclude=exclude)
    classwise = classwise_breakdown(center=center, region=region, exclude=exclude)

    scope_label = total.values.get("scope")
    rows = [
        ["Registrations", total.values.get("value")],
        ["YTD registration target", total.values.get("target")],
        ["Registration achieved %", _as_pct(total.values.get("achieved_pct"))],
        ["Admissions", adm.values.get("value")],
        ["Admission target", adm.values.get("target")],
        ["Admission achieved %", _as_pct(adm.values.get("achieved_pct"))],
        ["Registration → admission %", _as_pct(adm.values.get("conversion_pct"))],
        [f"Registrations in {monthly.values.get('month')}", monthly.values.get("value")],
        ["Monthly target", monthly.values.get("target")],
        ["Pending vs monthly target", monthly.values.get("pending")],
        ["Needed per day", monthly.values.get("daily_run_rate")],
        ["Largest class", classwise.values.get("largest_class")],
    ]
    return ToolResult(
        metric=metric,
        summary=f"Admissions summary for {scope_label}.",
        values={"registrations": total.values.get("value"),
                "admissions": adm.values.get("value"),
                "monthly": monthly.values.get("value"),
                "scope": scope_label},
        columns=["Measure", "Value"],
        rows=rows,
        provenance=total.provenance,
    )


def _as_pct(value: float | None) -> str | None:
    return None if value is None else f"{value * 100:.1f}%"
