"""Roll-ups that mirror the sheet's per-center tables and their TOTAL rows.

Counts roll up by addition; ARPU is a per-student rate and rolls up by re-averaging over
the wider population rather than by averaging the center averages.
"""
from __future__ import annotations

from ..data import registry
from ..data.schema import TABLE_CURRENT, TABLE_LAST, TABLE_TARGETS
from . import admissions, cancellations, finance, retention, revenue
from .query import fmt_int, pct, provenance, require
from .result import ChartSpec, ToolResult

# Metrics that can be rolled up, and how.
_METRICS = {
    "registrations": (admissions.fresh_registrations, "sum", "Registrations"),
    "admissions": (admissions.admissions_done, "sum", "Admissions"),
    "monthly_registrations": (admissions.monthly_registrations, "sum",
                              "Registrations this month"),
    "classwise": (admissions.classwise_breakdown, "sum", "Class-wise registrations"),
    "retention": (retention.retention, "sum", "Retained"),
    "first_emi": (finance.first_emi, "sum", "1st EMI and above"),
    "autopay": (finance.autopay, "sum", "Auto-pay set up"),
    "payment_mode": (finance.payment_modes, "sum", "Payment mode set up"),
    "eligible": (finance.eligibility, "sum", "Eligible"),
    "cancellations": (cancellations.cancellations, "sum", "Cancellations"),
    "arpu": (revenue.arpu, "rate", "ARPU"),
}

METRIC_NAMES = tuple(_METRICS)


def _resolve_metric(metric_name: str):
    key = (metric_name or "registrations").strip().lower()
    aliases = {"fresh_registrations": "registrations", "admissions_done": "admissions",
               "monthly": "monthly_registrations",
               "monthly_admissions": "monthly_registrations",
               "senior_retention": "retention", "retained": "retention",
               "churn": "cancellations", "revenue": "arpu", "eligibility": "eligible",
               "enach": "autopay", "payment_modes": "payment_mode"}
    return _METRICS.get(aliases.get(key, key)), aliases.get(key, key)


def region_rollup(metric_name: str = "registrations") -> ToolResult:
    """One row per region plus a grand total. Daily_tracker rows 5/30/34/48 and 49."""
    metric = "region_rollup"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked

    entry, key = _resolve_metric(metric_name)
    if entry is None:
        return ToolResult.unavailable(
            metric, f"{metric_name!r} cannot be rolled up. Available: "
                    f"{', '.join(METRIC_NAMES)}")
    fn, mode, label = entry

    rows: list[list[object]] = []
    total = 0.0
    weight = 0
    problems: list[str] = []
    for region in registry.all_regions():
        result = fn(region=region)
        if not result.ok:
            problems.append(f"{region}: {result.unavailable_reason or result.clarification}")
            rows.append([region, None])
            continue
        value = result.values.get("value")
        rows.append([region, _round(value)])
        if value is None:
            continue
        if mode == "sum":
            total += float(value)
        else:
            students = int(result.values.get("students") or 0)
            total += float(value) * students
            weight += students

    if mode == "sum":
        grand: float | None = total
    else:
        grand = (total / weight) if weight else None
    rows.append(["Grand Total", _round(grand)])

    if all(r[1] is None for r in rows[:-1]):
        return ToolResult.unavailable(
            metric, problems[0] if problems else f"no data for {label}")

    return ToolResult(
        metric=metric,
        summary=(f"{label} by region — grand total "
                 f"{fmt_int(grand) if mode == 'sum' else _round(grand)}."),
        values={"value": _round(grand), "metric": key, "regions": len(rows) - 1},
        columns=["Region", label],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Region", y=[label],
                        title=f"{label} by region"),
        provenance=provenance(
            metric, [TABLE_CURRENT], [], None, row_count=len(rows) - 1,
            notes=[f"{label} rolled up by {'addition' if mode == 'sum' else 'weighted average'}"]
                  + problems),
    )


def center_rollup(metric_name: str = "registrations",
                  region: str | None = None) -> ToolResult:
    """One row per center, highest first, with a subtotal."""
    metric = "center_rollup"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked

    entry, key = _resolve_metric(metric_name)
    if entry is None:
        return ToolResult.unavailable(
            metric, f"{metric_name!r} cannot be rolled up. Available: "
                    f"{', '.join(METRIC_NAMES)}")
    fn, mode, label = entry

    if region:
        from .filters import resolve_scope
        scope = resolve_scope(region=region)
        if not scope.ok:
            return ToolResult.needs_clarification(
                metric, scope.clarification or "", scope.candidates)
        centers = registry.centers_in_region(scope.region) if scope.region else []
        scope_label = scope.describe()
        region_name = scope.region
    else:
        centers = registry.all_centers()
        scope_label = "all centers"
        region_name = None

    rows: list[list[object]] = []
    total = 0.0
    weight = 0
    for center in centers:
        result = fn(center=center)
        if not result.ok:
            continue
        value = result.values.get("value")
        if value is None:
            continue
        rows.append([center, _round(value)])
        if mode == "sum":
            total += float(value)
        else:
            students = int(result.values.get("students") or 0)
            total += float(value) * students
            weight += students

    if not rows:
        return ToolResult.unavailable(metric, f"no {label} data for {scope_label}")

    rows.sort(key=lambda r: float(r[1] or 0), reverse=True)
    subtotal = total if mode == "sum" else ((total / weight) if weight else None)
    rows.append(["Subtotal", _round(subtotal)])

    return ToolResult(
        metric=metric,
        summary=(f"{label} for {len(rows) - 1} centers in {scope_label}; highest is "
                 f"{rows[0][0]} at {rows[0][1]}."),
        values={"value": _round(subtotal), "metric": key, "top_center": rows[0][0],
                "top_value": rows[0][1], "scope": scope_label},
        columns=["Center", label],
        rows=rows,
        chart=ChartSpec(kind="bar", x="Center", y=[label],
                        title=f"{label} by center — {scope_label}"),
        provenance=provenance(metric, [TABLE_CURRENT], [], None, row_count=len(rows) - 1),
    )


def _target_only_centers(seen: set[str], region: str | None) -> list[tuple]:
    """Summary-tab centers that have targets but no rows in this year's dump."""
    from ..core.database import execute
    from ..data import availability
    if not availability.is_available(TABLE_TARGETS):
        return []
    sql = (f"SELECT trim(center), reg_target, adm_target, retention_target "
           f"FROM {TABLE_TARGETS} WHERE center IS NOT NULL")
    params: list[object] = []
    if region:
        sql += " AND region = ?"
        params.append(region)
    known = {c.strip().lower() for c in seen}
    out = []
    for center, reg_t, adm_t, ret_t in execute(sql, params):
        if center.lower() in known or (reg_t is None and adm_t is None and ret_t is None):
            continue
        # The Summary tab spells it "pondicherry"; show the canonical capitalisation.
        out.append((center[:1].upper() + center[1:], reg_t, adm_t, ret_t))
    return out


def target_scoreboard(region: str | None = None) -> ToolResult:
    """Every center against its targets, with a TOTAL row. Summary!A1:M18.

    Registrations against the YTD target (B:D), admissions against the admission
    target (E:G), retention against the retention target (H:J), and admissions plus
    retention against their combined target (K:M).
    """
    metric = "target_scoreboard"
    blocked = require(metric, TABLE_CURRENT)
    if blocked:
        return blocked

    if region:
        from .filters import resolve_scope
        scope = resolve_scope(region=region)
        if not scope.ok:
            return ToolResult.needs_clarification(
                metric, scope.clarification or "", scope.candidates)
        centers = registry.centers_in_region(scope.region) if scope.region else []
        scope_label = scope.describe()
        region_name = scope.region
    else:
        centers = registry.all_centers()
        scope_label = "all centers"
        region_name = None

    rows: list[list[object]] = []
    sums = [0.0] * 8
    has_target = [False] * 4
    for center in centers:
        reg = admissions.fresh_registrations(center=center)
        adm = admissions.admissions_done(center=center)
        ret = retention.retention(center=center)
        if not reg.ok:
            continue
        reg_v, reg_t = reg.values.get("value"), reg.values.get("target")
        adm_v, adm_t = adm.values.get("value"), adm.values.get("target")
        ret_v = ret.values.get("value") if ret.ok else None
        ret_t = ret.values.get("target") if ret.ok else None
        tot_v = (adm_v or 0) + (ret_v or 0)
        tot_t = None if adm_t is None and ret_t is None else (adm_t or 0) + (ret_t or 0)
        cells = [(reg_v, reg_t), (adm_v, adm_t), (ret_v, ret_t), (tot_v, tot_t)]
        row: list[object] = [center]
        for i, (v, t) in enumerate(cells):
            row += [_round(t), v, _pctstr(pct(v, t))]
            sums[2 * i] += float(t or 0)
            sums[2 * i + 1] += float(v or 0)
            has_target[i] = has_target[i] or t is not None
        rows.append(row)

    # A center with a target but no students yet (Pondicherry at launch) is still in
    # the Summary TOTAL, so leaving it out would overstate achievement.
    for center, reg_t, adm_t, ret_t in _target_only_centers(
            {r[0] for r in rows}, region_name):
        tot_t = None if adm_t is None and ret_t is None else (adm_t or 0) + (ret_t or 0)
        row = [center]
        for i, t in enumerate((reg_t, adm_t, ret_t, tot_t)):
            row += [_round(t), 0, _pctstr(pct(0, t))]
            sums[2 * i] += float(t or 0)
            has_target[i] = has_target[i] or t is not None
        rows.append(row)

    if not rows:
        return ToolResult.unavailable(metric, f"no centers loaded for {scope_label}")
    if not any(has_target):
        return ToolResult.unavailable(
            metric, "targets (the Summary tab) are not loaded, so achievement cannot be "
                    "scored")

    rows.sort(key=lambda r: -float(r[2] or 0))
    total: list[object] = ["TOTAL"]
    for i in range(4):
        t = sums[2 * i] if has_target[i] else None
        v = sums[2 * i + 1]
        total += [_round(t), _round(v), _pctstr(pct(v, t))]
    rows.append(total)

    return ToolResult(
        metric=metric,
        summary=(f"Target achievement for {len(rows) - 1} centers in {scope_label}: "
                 f"{fmt_int(sums[1])} registrations against {fmt_int(sums[0])} "
                 f"({_pctstr(pct(sums[1], sums[0])) or 'n/a'}), {fmt_int(sums[3])} "
                 f"admissions against {fmt_int(sums[2])}, {fmt_int(sums[5])} retained "
                 f"against {fmt_int(sums[4])}."),
        values={"value": _round(sums[1]), "registrations": _round(sums[1]),
                "reg_target": _round(sums[0]), "admissions": _round(sums[3]),
                "adm_target": _round(sums[2]), "retained": _round(sums[5]),
                "retention_target": _round(sums[4]), "centers": len(rows) - 1,
                "scope": scope_label},
        columns=["Center", "Reg target", "Registrations", "Reg %",
                 "Adm target", "Admissions", "Adm %",
                 "Retention target", "Retained", "Retention %",
                 "Total target", "Adm + retention", "Total %"],
        rows=rows,
        provenance=provenance(metric, [TABLE_CURRENT, TABLE_LAST, TABLE_TARGETS], [],
                              None, row_count=len(rows) - 1),
    )


def _round(value: object) -> object:
    """Counts stay integers; rates keep two decimals."""
    if value is None:
        return None
    if isinstance(value, float):
        return int(value) if value.is_integer() else round(value, 2)
    return value


def _pctstr(value: float | None) -> str | None:
    return None if value is None else f"{value * 100:.1f}%"
