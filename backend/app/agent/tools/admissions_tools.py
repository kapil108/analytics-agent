"""Admissions tools. Wrappers only — the logic lives in analytics/admissions.py."""
from __future__ import annotations

import datetime as dt

from ...analytics import admissions
from ...analytics.result import ToolResult
from .registry import (AdmissionsClasswiseParams, AdmissionsCompareParams,
                       AdmissionsDailyParams, AdmissionsFilterParams,
                       AdmissionsMonthlyParams, AdmissionsScopeParams,
                       AdmissionsTrendParams, ConversionTrendParams, WalkinParams, tool)


@tool("get_fresh_registrations",
      "Registrations this academic year for a center, a city, a region or the whole "
      "organisation, with the YTD registration target and achievement percentage. "
      "This is the headline 'how many registrations do we have' number.",
      AdmissionsFilterParams)
def get_fresh_registrations(center: str | None = None, region: str | None = None,
                            exclude: str | None = None,
                            classes: list[str] | None = None) -> ToolResult:
    return admissions.fresh_registrations(center=center, region=region,
                                          exclude=exclude, classes=classes)


@tool("get_admissions_done",
      "Admissions (students whose enrollment status is 'Admission'), with the admission "
      "target, achievement percentage and the registration-to-admission conversion "
      "rate. Use for 'how many admissions' or 'admissions vs target'.",
      AdmissionsFilterParams)
def get_admissions_done(center: str | None = None, region: str | None = None,
                        exclude: str | None = None,
                        classes: list[str] | None = None) -> ToolResult:
    return admissions.admissions_done(center=center, region=region, exclude=exclude,
                                      classes=classes)


@tool("get_monthly_registrations",
      "Registrations in one calendar month, with this month's target, achievement "
      "percentage, how many more are needed and the daily run rate required. Use "
      "months_back=0 for this month and months_back=1 for last month.",
      AdmissionsMonthlyParams)
def get_monthly_registrations(center: str | None = None, region: str | None = None,
                              months_back: int = 0, exclude: str | None = None,
                              classes: list[str] | None = None) -> ToolResult:
    return admissions.monthly_registrations(center=center, region=region,
                                            months_back=months_back, exclude=exclude,
                                            classes=classes)


@tool("get_dod_registrations",
      "Day-on-day registration counts for the most recent days, as a dated series. Use "
      "for 'yesterday', 'daily trend' or 'last N days' questions. Pass 'compare' with "
      "two or more scopes to chart them together instead of calling this repeatedly.",
      AdmissionsDailyParams)
def get_dod_registrations(center: str | None = None, region: str | None = None,
                          days: int = 20, exclude: str | None = None,
                          classes: list[str] | None = None,
                          compare: list[str] | None = None) -> ToolResult:
    return admissions.dod_registrations(center=center, region=region, days=days,
                                        exclude=exclude, classes=classes,
                                        compare=compare)


@tool("get_monthly_trend",
      "Month-by-month registration counts this season, oldest first. Use for 'trend "
      "over months', 'month on month' or 'how has it changed' questions. Pass 'compare' "
      "with two or more scopes to chart them together instead of calling this "
      "repeatedly.",
      AdmissionsTrendParams)
def get_monthly_trend(center: str | None = None, region: str | None = None,
                      months: int = 12, exclude: str | None = None,
                      classes: list[str] | None = None,
                      compare: list[str] | None = None) -> ToolResult:
    return admissions.monthly_trend(center=center, region=region, months=months or 12,
                                    exclude=exclude, classes=classes, compare=compare)


@tool("get_conversion_trend",
      "Registrations, admissions and the registration-to-admission conversion rate for "
      "each month of the season. Use for 'conversion', 'how many registrations became "
      "admissions' or 'registration vs admission by month'.",
      ConversionTrendParams)
def get_conversion_trend(center: str | None = None, region: str | None = None,
                         months: int = 12, exclude: str | None = None,
                         classes: list[str] | None = None) -> ToolResult:
    return admissions.conversion_trend(center=center, region=region, months=months or 12,
                                       exclude=exclude, classes=classes)


@tool("get_classwise_breakdown",
      "Registrations split across the nine classes (8th, 9th, 10th, 11th JEE, 11th NEET, "
      "12th JEE, 12th NEET, Dropper JEE, Dropper NEET). 'fresh_only' leaves out "
      "retention schemes. Supports 'classes' to narrow, 'compare' to chart the class mix "
      "of two or more scopes side by side, and 'chart_kind' ('bar' or 'pie').",
      AdmissionsClasswiseParams)
def get_classwise_breakdown(center: str | None = None, region: str | None = None,
                            classes: list[str] | None = None,
                            exclude: str | None = None,
                            compare: list[str] | None = None,
                            chart_kind: str | None = None,
                            fresh_only: bool = False) -> ToolResult:
    return admissions.classwise_breakdown(center=center, region=region, classes=classes,
                                          exclude=exclude, compare=compare,
                                          chart_kind=chart_kind, fresh_only=fresh_only)


@tool("get_stream_breakdown",
      "Per stream (IIT-JEE, NEET, KCET, BOARD_EXAM): registrations, admissions, average "
      "discount, loan/ENACH count and ARPU. Use for stream-wise or 'JEE vs NEET' "
      "questions.",
      AdmissionsScopeParams)
def get_stream_breakdown(center: str | None = None, region: str | None = None,
                         exclude: str | None = None) -> ToolResult:
    return admissions.stream_breakdown(center=center, region=region, exclude=exclude)


@tool("get_yoy_comparison",
      "This season's registrations so far against the same dates last academic year, "
      "month by month: fresh, re-registration and total, with growth percentages. Use "
      "for 'vs last year', 'YoY', 'growth' or 'LY vs TY' questions.",
      AdmissionsScopeParams)
def get_yoy_comparison(center: str | None = None, region: str | None = None,
                       exclude: str | None = None) -> ToolResult:
    return admissions.yoy_comparison(center=center, region=region, exclude=exclude)


@tool("get_walkin_conversion",
      "Walk-in enquiries and how many converted to registration in a date range, per "
      "center, with the conversion rate. Defaults to this month.",
      WalkinParams)
def get_walkin_conversion(center: str | None = None, region: str | None = None,
                          start: dt.date | None = None,
                          end: dt.date | None = None) -> ToolResult:
    return admissions.walkin_conversion(center=center, region=region, start=start,
                                        end=end)


@tool("get_pending_registrations",
      "How many more registrations are needed to hit this month's target, and how many "
      "a day that requires over the days left.",
      AdmissionsScopeParams)
def get_pending_registrations(center: str | None = None, region: str | None = None,
                              exclude: str | None = None) -> ToolResult:
    return admissions.pending_registrations(center=center, region=region, exclude=exclude)


@tool("get_admissions_summary",
      "Every admissions headline for one scope in a single call: registrations and YTD "
      "target, admissions and target, conversion, this month against its target with "
      "the daily run rate, and the largest class. Prefer this over several separate "
      "calls when the question is broad.",
      AdmissionsScopeParams)
def get_admissions_summary(center: str | None = None, region: str | None = None,
                           exclude: str | None = None) -> ToolResult:
    return admissions.admissions_summary(center=center, region=region, exclude=exclude)
