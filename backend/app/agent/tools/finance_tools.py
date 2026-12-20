"""Finance, revenue, retention and cancellation tools. Wrappers only."""
from __future__ import annotations

from ...analytics import cancellations, finance, retention, revenue
from ...analytics.result import ToolResult
from .registry import (ArpuBreakdownParams, DiscountParams, EmiFunnelParams,
                       RegionLimitParams, RegionParams, ScopeParams, tool)


# ---------- payments ----------

@tool("get_payment_modes",
      "How registrations are paying: auto-pay (ENACH or FlexiPay), loan, lump sum, and "
      "the total with a payment mode set up, each as a share of registrations.",
      ScopeParams)
def get_payment_modes(center: str | None = None, region: str | None = None) -> ToolResult:
    return finance.payment_modes(center=center, region=region)


@tool("get_autopay",
      "How many students have auto-pay set up (ENACH or FlexiPay completed), and the "
      "share of registrations. The 'AutoSetup done' figure.",
      ScopeParams)
def get_autopay(center: str | None = None, region: str | None = None) -> ToolResult:
    return finance.autopay(center=center, region=region)


@tool("get_enach_penetration",
      "ENACH share of registrations overall and for registrations in the last 48 and "
      "24 hours. Use for 'ENACH %', 'autopay penetration' or 'recent autopay' questions.",
      ScopeParams)
def get_enach_penetration(center: str | None = None,
                          region: str | None = None) -> ToolResult:
    return finance.enach_penetration(center=center, region=region)


@tool("get_first_emi",
      "How many students have paid beyond the booking token (1st EMI and above), with "
      "the share of registrations.",
      ScopeParams)
def get_first_emi(center: str | None = None, region: str | None = None) -> ToolResult:
    return finance.first_emi(center=center, region=region)


@tool("get_emi_funnel",
      "The EMI funnel: registrations, 1st EMI and above, 2nd EMI and above, 3rd EMI and "
      "above, and beyond, with stage-to-stage ratios. Use for EMI collection, '2nd EMI' "
      "or 'how many have paid' questions. seniors_only for students enrolled more than "
      "a year.",
      EmiFunnelParams)
def get_emi_funnel(center: str | None = None, region: str | None = None,
                   seniors_only: bool = False) -> ToolResult:
    return finance.emi_funnel(center=center, region=region, seniors_only=seniors_only)


@tool("get_eligibility",
      "Eligibility of registrations (fee and form complete) and the reasons for not "
      "being eligible — fee pending, incomplete form, both — plus batch allotment and "
      "eligible students still without a batch.",
      ScopeParams)
def get_eligibility(center: str | None = None, region: str | None = None) -> ToolResult:
    return finance.eligibility(center=center, region=region)


@tool("get_fee_collection",
      "Fees billed and collected in crores for active registrations, with the "
      "collection percentage.",
      ScopeParams)
def get_fee_collection(center: str | None = None, region: str | None = None) -> ToolResult:
    return finance.fee_collection(center=center, region=region)


@tool("get_discount_mix",
      "Average discount and how registrations split by concession type (Early bird, "
      "RBH, NSAT, Retention, EBD...) or by discount-percentage band.",
      DiscountParams)
def get_discount_mix(center: str | None = None, region: str | None = None,
                     by: str = "category") -> ToolResult:
    return finance.discount_mix(center=center, region=region, by=by)


@tool("get_finance_summary",
      "Every finance headline for one scope in a single call: registrations, EMI "
      "progress, payment modes, eligibility and collection. Prefer this over several "
      "separate calls when the question is broad.",
      ScopeParams)
def get_finance_summary(center: str | None = None,
                        region: str | None = None) -> ToolResult:
    return finance.finance_summary(center=center, region=region)


# ---------- retention ----------

@tool("get_retention",
      "How many of last academic year's students have re-enrolled this year, against "
      "the retention target, with the retention rate and their ARPU.",
      ScopeParams)
def get_retention(center: str | None = None, region: str | None = None) -> ToolResult:
    return retention.retention(center=center, region=region)


@tool("get_total_achievement",
      "Fresh admissions plus retained students against their combined target — the "
      "sheet's 'Total Fresh Adm + Retention'.",
      ScopeParams)
def get_total_achievement(center: str | None = None,
                          region: str | None = None) -> ToolResult:
    return retention.total_achievement(center=center, region=region)


# ---------- revenue ----------

@tool("get_arpu",
      "Average revenue per user for a scope: across registrations and across "
      "admissions, with the student count behind each.",
      ScopeParams)
def get_arpu(center: str | None = None, region: str | None = None) -> ToolResult:
    return revenue.arpu(center=center, region=region)


@tool("get_arpu_by_center",
      "ARPU for every center, lowest first, with the student count and average discount "
      "behind each. Use to compare centers on per-student revenue.",
      RegionParams)
def get_arpu_by_center(region: str | None = None) -> ToolResult:
    return revenue.arpu_by_center(region=region)


@tool("get_arpu_breakdown",
      "ARPU split by stream (IIT-JEE, NEET, KCET, BOARD_EXAM) or by class.",
      ArpuBreakdownParams)
def get_arpu_breakdown(center: str | None = None, region: str | None = None,
                       by: str = "stream") -> ToolResult:
    return revenue.arpu_breakdown(center=center, region=region, by=by)


# ---------- cancellations ----------

@tool("get_cancellations",
      "Cancelled registrations and the churn rate for a scope.",
      ScopeParams)
def get_cancellations(center: str | None = None, region: str | None = None) -> ToolResult:
    return cancellations.cancellations(center=center, region=region)


@tool("get_cancellations_by_center",
      "Cancellations and churn rate per center, highest churn first. Use to find which "
      "centers have a cancellation problem.",
      RegionLimitParams)
def get_cancellations_by_center(region: str | None = None, limit: int = 15) -> ToolResult:
    return cancellations.cancellations_by_center(region=region, limit=limit)
