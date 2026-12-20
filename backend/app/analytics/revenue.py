"""ARPU from the Summary (M101:N101), Stream_Wise_Data (R4:U4) and Working (B23) tabs.

ARPU is the average of the `arpu` column over ARPU-validated (`arpu_check` = "Yes")
registrations. It is a rate: it rolls up by re-averaging over the wider population,
never by summing or by averaging center averages.

Summary!M101 points at AY27 column R, which in this year's tab is `total_refund` (the
column was inserted at R; `arpu` moved to AU), so the sheet's ARPU cells read 0. The
Stream_Wise_Data tab reads the right column, and this module follows it.
"""
from __future__ import annotations

from ..core.database import execute
from ..data.schema import CLASSES, STREAMS, TABLE_CURRENT
from .filters import (ADMITTED, ARPU_CHECKED, NOT_FREE, REGISTERED, Scope,
                      resolve_scope)
from .query import avg_column, count_rows, fmt_money, provenance, require
from .result import ChartSpec, ToolResult

# Summary!M101 population: ARPU-validated registrations.
_ARPU_FILTERS = [*REGISTERED, ARPU_CHECKED]
# Summary!N101 "ARPU Adm" — the sheet's formula repeats M101 verbatim; the admission
# filter its header names is applied here.
_ARPU_ADM_FILTERS = [ADMITTED, NOT_FREE, ARPU_CHECKED]


def arpu(center: str | None = None, region: str | None = None) -> ToolResult:
    """ARPU of registrations and of admissions for a scope."""
    metric = "arpu"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked
    scope = resolve_scope(center, region)
    if not scope.ok:
        return ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)

    clauses = [*scope.clauses, *_ARPU_FILTERS]
    value = avg_column(TABLE_CURRENT, "arpu", clauses, scope.params)
    if value is None:
        return ToolResult.unavailable(
            metric, f"no ARPU-validated registrations match {scope.describe()}")
    population = count_rows(TABLE_CURRENT, clauses, scope.params)

    adm_clauses = [*scope.clauses, *_ARPU_ADM_FILTERS]
    adm_value = avg_column(TABLE_CURRENT, "arpu", adm_clauses, scope.params)
    adm_population = count_rows(TABLE_CURRENT, adm_clauses, scope.params)

    summary = (f"ARPU at {scope.describe()} is {fmt_money(value)} across "
               f"{population:,} registrations")
    if adm_value is not None:
        summary += f"; {fmt_money(adm_value)} across {adm_population:,} admissions"
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "students": population,
                "arpu_admissions": adm_value, "admissions": adm_population,
                "scope": scope.describe()},
        provenance=provenance(
            metric, [TABLE_CURRENT], clauses, scope, row_count=population,
            notes=["reads the arpu column; the Summary tab's ARPU cells point at "
                   "total_refund and show 0"]),
    )


def arpu_by_center(region: str | None = None) -> ToolResult:
    """ARPU for every center, lowest first, with the students behind each average."""
    metric = "arpu_by_center"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked

    clauses = list(_ARPU_FILTERS)
    params: list[object] = []
    scope = Scope(label="all centers")
    if region:
        scope = resolve_scope(region=region)
        if not scope.ok:
            return ToolResult.needs_clarification(
                metric, scope.clarification or "", scope.candidates)
        clauses = [*scope.clauses, *clauses]
        params = [*scope.params]

    where = " AND ".join(clauses)
    rows = execute(
        f"SELECT center, AVG(arpu) AS arpu, COUNT(*) AS students, "
        f"AVG(pct_discount) AS discount FROM {TABLE_CURRENT} "
        f"WHERE {where} GROUP BY center ORDER BY arpu ASC", params)

    table = [[r[0], round(float(r[1]), 2), int(r[2]),
              None if r[3] is None else round(float(r[3]), 1)] for r in rows]
    if not table:
        return ToolResult.unavailable(
            metric, f"no ARPU-validated registrations for {scope.describe()}")

    lowest = table[0]
    return ToolResult(
        metric=metric,
        summary=(f"ARPU across {len(table)} centers for {scope.describe()}; lowest is "
                 f"{lowest[0]} at {fmt_money(lowest[1])}."),
        values={"centers": len(table), "lowest_center": lowest[0],
                "lowest_arpu": lowest[1], "scope": scope.describe()},
        columns=["Center", "ARPU", "Students", "Avg discount %"],
        rows=table,
        chart=ChartSpec(kind="bar", x="Center", y=["ARPU"],
                        title=f"ARPU by center — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], clauses, scope,
                              row_count=len(table)),
    )


def arpu_breakdown(center: str | None = None, region: str | None = None,
                   by: str = "stream") -> ToolResult:
    """ARPU per stream (Stream_Wise_Data!R4:U4) or per class (Working!B23)."""
    metric = "arpu_breakdown"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked
    scope = resolve_scope(center, region)
    if not scope.ok:
        return ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)

    by_class = (by or "stream").lower().startswith("class")
    column, values, label = (("class_course", CLASSES, "Class") if by_class
                             else ("stream", STREAMS, "Stream"))
    rows = []
    for item in values:
        clauses = [*scope.clauses, *_ARPU_FILTERS, f"lower({column}) = ?"]
        params = [*scope.params, item.lower()]
        avg = avg_column(TABLE_CURRENT, "arpu", clauses, params)
        n = count_rows(TABLE_CURRENT, clauses, params)
        rows.append([item, None if avg is None else round(avg), n])
    if not any(r[2] for r in rows):
        return ToolResult.unavailable(
            metric, f"no ARPU-validated registrations for {scope.describe()}")
    best = max((r for r in rows if r[1] is not None), key=lambda r: r[1])
    return ToolResult(
        metric=metric,
        summary=(f"ARPU by {label.lower()} at {scope.describe()}: highest is {best[0]} "
                 f"at {fmt_money(best[1])}."),
        values={"highest": best[0], "highest_arpu": best[1], "scope": scope.describe()},
        columns=[label, "ARPU", "Students"],
        rows=rows,
        chart=ChartSpec(kind="bar", x=label, y=["ARPU"],
                        title=f"ARPU by {label.lower()} — {scope.describe()}"),
        provenance=provenance(metric, [TABLE_CURRENT], [*_ARPU_FILTERS], scope,
                              row_count=sum(r[2] for r in rows)),
    )
