"""Retention: last year's students who re-enrolled this year. Summary!H2:M2.

Reads LAST year's dump. A student is retained when last year's tab marks them
"Retained" in its this-year enrollment column (AY26!AR "ay27_enrollment_status"),
counted among last year's registrations (not "Less than Registration", not free).
"""
from __future__ import annotations

from ..data.schema import CURRENT_AY, LAST_AY, TABLE_CURRENT, TABLE_LAST
from . import admissions
from .filters import ARPU_CHECKED, NOT_FREE, REGISTERED, RETAINED, resolve_scope
from .query import (avg_column, count_rows, fmt_int, fmt_money, fmt_pct, pct, provenance,
                    require, target_lookup)
from .result import ToolResult

_RETAINED = [*REGISTERED, RETAINED]


def retention(center: str | None = None, region: str | None = None) -> ToolResult:
    """Retained students against the retention target. Summary!H2:J2.

    Also reports their ARPU and discount (Summary!O101, R101), which read AY26's own
    `arpu` and `% Discount` columns for the retained students.
    """
    metric = "retention"
    blocked = require(metric, TABLE_LAST)
    if blocked:
        return blocked
    scope = resolve_scope(center, region)
    if not scope.ok:
        return ToolResult.needs_clarification(
            metric, scope.clarification or "", scope.candidates)

    clauses = [*scope.clauses, *_RETAINED]
    value = count_rows(TABLE_LAST, clauses, scope.params)
    base = count_rows(TABLE_LAST, [*scope.clauses, *REGISTERED], scope.params)
    target = target_lookup("retention_target", scope)
    achieved = pct(value, target)        # J2 = IFERROR(I2/H2, 0)

    # O101 / R101 drop the "Less than Registration" test; reproduced as published.
    quality = [*scope.clauses, NOT_FREE, RETAINED]
    arpu = avg_column(TABLE_LAST, "arpu", [*quality, ARPU_CHECKED], scope.params)
    discount = avg_column(TABLE_LAST, "pct_discount", quality, scope.params)

    summary = (f"{fmt_int(value)} of {fmt_int(base)} {LAST_AY} students at "
               f"{scope.describe()} have been retained into {CURRENT_AY} "
               f"({fmt_pct(pct(value, base))})")
    if target:
        summary += (f", against a retention target of {fmt_int(target)} "
                    f"({fmt_pct(achieved)} achieved)")
    if arpu is not None:
        summary += f". Their {LAST_AY} ARPU was {fmt_money(arpu)}"
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "target": target, "achieved_pct": achieved,
                "last_year_registrations": base, "retention_rate": pct(value, base),
                "arpu": None if arpu is None else round(arpu, 2),
                "avg_discount_percent": None if discount is None else round(discount, 2),
                "scope": scope.describe()},
        provenance=provenance(metric, [TABLE_LAST], clauses, scope, row_count=value),
    )


def total_achievement(center: str | None = None, region: str | None = None) -> ToolResult:
    """Fresh admissions plus retention, against their combined target. Summary!K2:M2."""
    metric = "total_achievement"
    blocked = require(metric, TABLE_CURRENT, TABLE_LAST)
    if blocked:
        return blocked
    adm = admissions.admissions_done(center=center, region=region)
    if not adm.ok:
        return adm
    ret = retention(center=center, region=region)
    if not ret.ok:
        return ret

    adm_n, ret_n = int(adm.values["value"]), int(ret.values["value"])
    value = adm_n + ret_n                                         # L2 = F2 + I2
    adm_t, ret_t = adm.values.get("target"), ret.values.get("target")
    # K2 = SUM(H2, E2): SUM treats a blank target as zero, so one missing half still
    # yields a combined target, as in the sheet.
    target = None if adm_t is None and ret_t is None else (adm_t or 0) + (ret_t or 0)
    achieved = pct(value, target)                                 # M2
    scope_label = adm.values.get("scope")
    summary = (f"{fmt_int(value)} fresh admissions plus retained students at "
               f"{scope_label} ({fmt_int(adm_n)} admissions + {fmt_int(ret_n)} retained)")
    if target:
        summary += f" against a combined target of {fmt_int(target)} ({fmt_pct(achieved)})"
    return ToolResult(
        metric=metric,
        summary=summary + ".",
        values={"value": value, "admissions": adm_n, "retained": ret_n,
                "target": target, "achieved_pct": achieved, "scope": scope_label},
        columns=["Measure", "Achieved", "Target", "Achieved %"],
        rows=[["Fresh admissions", adm_n, adm_t, _pctstr(adm.values.get("achieved_pct"))],
              ["Retention", ret_n, ret_t, _pctstr(ret.values.get("achieved_pct"))],
              ["Total", value, target, _pctstr(achieved)]],
        provenance=adm.provenance,
    )


def _pctstr(value: float | None) -> str | None:
    return None if value is None else f"{value * 100:.1f}%"
