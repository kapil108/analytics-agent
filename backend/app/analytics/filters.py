"""Shared SQL predicates, declared exactly once.

Every status test the workbook uses lives here, with the formula it came from. Business
logic is not written inline in the tool functions: the sheet applies slightly different
filter sets to different metrics, and that is only auditable if they sit side by side.

Source: the "South AP&TS Report" workbook (Summary, BH INPUT, Autopay, Stream_Wise_Data,
Discount, Working and comparison tabs). Column letters are the AY tab's.

COUNTIFS compares text case-insensitively and treats a blank cell as matching any "<>x"
test, so every predicate here is written case-insensitively and NULL-safe.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..data import registry
from ..data.schema import CLASSWISE_TOKENS

# ---------- the registration base (Summary!C2) ----------
# AM:AM <> "*Less*" — enrollment status is not "Less than Registration".
NOT_LESS = "COALESCE(enrollment_status, '') NOT ILIKE '%less%'"
# AI:AI = FALSE
NOT_FREE = "free_admission = FALSE"
# A registration, in every tab that counts one.
REGISTERED = [NOT_LESS, NOT_FREE]

# ---------- admission (Summary!F2) ----------
# AM:AM = "Admission". Note: not combined with NOT_LESS in the sheet; "Admission" can
# never contain "less", so the two are equivalent.
ADMITTED = "lower(COALESCE(enrollment_status, '')) = 'admission'"

# ---------- retention (Summary!I2, read from LAST year's tab) ----------
# AY26!AR:AR = "Retained" — last year's student re-enrolled this year.
RETAINED = "lower(COALESCE(retained_status, '')) = 'retained'"

# ---------- payment mode (Summary!N2, O2, P2) ----------
_EP = "lower(COALESCE(ep_status, ''))"
# N2: ENACH + FlexiPay_Completed.
AUTOPAY = f"{_EP} IN ('enach', 'flexipay_completed')"
# O2: LOAN + READY_FOR_DISBURSAL.
LOAN = f"{_EP} IN ('loan', 'ready_for_disbursal')"
# P2: none of those four, and fully paid.
LUMPSUM = (f"{_EP} NOT IN ('loan', 'ready_for_disbursal', 'enach', 'flexipay_completed') "
           "AND lower(COALESCE(newpayment_checks, '')) = 'total paid'")
# Autopay!C2: the Autopay tab counts ENACH alone, not FlexiPay.
ENACH = f"{_EP} = 'enach'"
# Stream_Wise_Data!N4 "LOAN/ENACH": any payment mode that is not cancelled.
FINANCED = f"{_EP} <> '' AND {_EP} NOT LIKE '%cancelled%'"

# ---------- payment milestone (newpayment_checks, U:U) ----------
# U:U <> "*Token*". A substring test: "Token Only", "Less than Token" and "Paid btw
# Token & 1st EMI" all contain it.
_PAY = "lower(COALESCE(newpayment_checks, ''))"
PAST_TOKEN = f"{_PAY} NOT LIKE '%token%'"            # Summary!D101 "1st EMI and above"
PAST_1ST_EMI = f"{_PAY} <> '1st emi paid'"           # Summary!E154
PAST_2ND_EMI = f"{_PAY} <> '2nd emi paid'"           # Summary!G154
PAST_3RD_EMI = f"{_PAY} <> '3rd emi paid'"           # Summary!J154
TOTAL_PAID = f"{_PAY} = 'total paid'"

# ---------- form, eligibility, batch ----------
CANCELLED = "lower(COALESCE(form_status, '')) = 'admission cancelled'"   # Summary!R2
ELIGIBLE = "lower(COALESCE(eligibility_status, '')) = 'eligible'"      # Summary!S2
# Summary!G101..I101 match "*Incomplete Form*", "*Fee Pending*", "*Both*".
INCOMPLETE_FORM = "COALESCE(eligibility_status, '') ILIKE '%incomplete form%'"
FEE_PENDING = "COALESCE(eligibility_status, '') ILIKE '%fee pending%'"
BOTH_PENDING = "COALESCE(eligibility_status, '') ILIKE '%both%'"
BATCH_ALLOTTED = "lower(COALESCE(batch, '')) <> 'no batch'"            # Summary!U2
NO_BATCH = "lower(COALESCE(batch, '')) = 'no batch'"                   # Summary!L101

# ---------- other ----------
ARPU_CHECKED = "lower(COALESCE(arpu_check, '')) = 'yes'"               # AK:AK = "Yes"
SENIOR = "enrolled_years > 1"                                          # Summary!B175
ACTIVE = "lower(COALESCE(status, '')) = 'active'"                       # Working!C2
# Retention schemes carry "- R" in the scheme name. Summary!B256 (class-wise fresh)
# tests "contains"; the comparison tab tests "ends with". Both are kept, named apart.
FRESH_SCHEME = "COALESCE(newscheme, '') NOT ILIKE '%- r%'"
FRESH_SCHEME_SUFFIX = "COALESCE(newscheme, '') NOT ILIKE '%- r'"
# Summary!C128: walk-in conversion counts only registrations paid above 3,499.
PAID_OVER_3499 = "fees_paid > 3499"


@dataclass
class Scope:
    """A resolved center/region/city filter, or a reason it could not be resolved."""

    center: str | None = None
    region: str | None = None
    label: str = "all centers"
    clauses: list[str] = field(default_factory=list)
    params: list[Any] = field(default_factory=list)
    clarification: str | None = None
    candidates: list[str] = field(default_factory=list)
    # City groups and exclusions resolve to an explicit center list rather than one name.
    city: str | None = None
    centers: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.clarification is None

    def describe(self) -> str:
        return self.label


def resolve_scope(center: str | None = None, region: str | None = None,
                  exclude: str | None = None) -> Scope:
    """Turn free-text center/region/city input into SQL predicates.

    The workbook matches center AND region together (F:F and A:A). Center-to-region
    is one-to-one in the data, so pinning both is faithful and guards against a
    center name that ever appears under two regions.

    `exclude` subtracts a center, city or region from whatever the rest of the scope
    selected, which is what "Mumbai versus the rest of Maharashtra" needs. Comparing a
    part against the whole double-counts the part, so the exclusion has to happen in SQL
    rather than by subtracting two answers afterwards.
    """
    term = center or region
    scope = _base_scope(term)
    if (not scope.ok or not exclude or str(exclude).strip().lower() in _NO_EXCLUSION_WORDS):
        return scope
    if _means_everything(exclude):
        return Scope(clarification=(
            f"Excluding '{exclude}' would leave nothing to count. Which center, city or "
            f"region should be left out?"))
    return _with_exclusion(scope, str(exclude))


# Words a model (or a user) passes when it means "no filter". Refusing them turned
# "overall eligibility" into a needless "which center?" question.
_ALL_SCOPE_WORDS = {"all", "all centers", "all centres", "all center", "all centre",
                    "overall", "total", "everything", "all regions", "organisation",
                    "organization", "company", "global", "national", "all india", "india",
                    "entire", "whole", "any", "sab", "sabhi", "pura", "poora"}
# Words meaning "exclude nothing" — a model fills the optional field rather than omit it.
_NO_EXCLUSION_WORDS = {"none", "no", "nil", "null", "na", "n/a", "nothing", "-", ""}


def _norm_scope_word(term: object) -> str:
    return " ".join(str(term).lower().replace("-", " ").split())


# Filler around those words: "the whole organisation", "organisation-wide",
# "overall data". The tool descriptions say "omit for the whole organisation", and
# models echo that phrase back as the value.
_ALL_SCOPE_FILLER = {"the", "whole", "entire", "all", "overall", "total", "wide",
                     "of", "data", "level", "our", "my", "across", "every", "full"}
_ALL_SCOPE_NOUNS = {"organisation", "organization", "org", "company", "centers",
                    "centres", "center", "centre", "regions", "branches", "india",
                    "business", "network"}


def _means_everything(term: object) -> bool:
    norm = _norm_scope_word(term)
    if norm in _ALL_SCOPE_WORDS:
        return True
    words = [w for w in norm.split() if w not in _ALL_SCOPE_FILLER]
    # Only filler ("overall data") or filler plus a whole-organisation noun.
    return not words or all(w in _ALL_SCOPE_NOUNS for w in words)


def _base_scope(term: str | None) -> Scope:
    if not term or not str(term).strip():
        return Scope(label="all centers")
    if _means_everything(term):
        return Scope(label="all centers")

    resolution = registry.resolve(str(term))

    if resolution.kind == "center":
        clauses = ["center = ?"]
        params: list[Any] = [resolution.value]
        if resolution.region:
            clauses.append("region = ?")
            params.append(resolution.region)
        return Scope(center=resolution.value, region=resolution.region,
                     label=str(resolution.value), clauses=clauses, params=params,
                     centers=[str(resolution.value)])

    if resolution.kind == "city":
        members = resolution.members
        placeholders = ", ".join("?" for _ in members)
        clauses = [f"center IN ({placeholders})"]
        params = list(members)
        if resolution.region:
            clauses.append("region = ?")
            params.append(resolution.region)
        return Scope(city=resolution.value, region=resolution.region,
                     label=f"{resolution.value} ({len(members)} centers)",
                     clauses=clauses, params=params, centers=members)

    if resolution.kind == "region":
        members = registry.centers_in_region(str(resolution.value))
        return Scope(region=resolution.value, label=f"{resolution.value} region",
                     clauses=["region = ?"], params=[resolution.value], centers=members)

    if resolution.kind == "ambiguous":
        options = ", ".join(resolution.candidates)
        return Scope(
            clarification=(f"{term!r} matches centers in more than one city. Which did "
                           f"you mean: {options}?"),
            candidates=resolution.candidates)

    known = ", ".join(resolution.candidates[:8]) if resolution.candidates else "none loaded"
    return Scope(
        clarification=(f"I do not recognise {term!r} as a center, city or region. "
                       f"Known centers include: {known}."),
        candidates=resolution.candidates)


def _with_exclusion(scope: Scope, exclude: str) -> Scope:
    """Subtract a center, city or region from an already-resolved scope."""
    removed = _base_scope(exclude)
    if not removed.ok:
        return Scope(clarification=removed.clarification, candidates=removed.candidates)

    clauses = list(scope.clauses)
    params = list(scope.params)
    # Excluding a whole region is one predicate; only a center or city needs the list.
    if removed.region and not removed.center and not removed.city:
        clauses.append("region <> ?")
        params.append(removed.region)
    else:
        placeholders = ", ".join("?" for _ in removed.centers)
        clauses.append(f"center NOT IN ({placeholders})")
        params.extend(removed.centers)

    # Only meaningful when the base scope enumerated its centers; a bare region does.
    remaining = [c for c in scope.centers if c not in set(removed.centers)]
    label = f"{scope.label} excluding {_plain_name(removed)}"
    if remaining:
        label += f" ({len(remaining)} centers)"
    return Scope(center=scope.center, region=scope.region, city=scope.city,
                 label=label, clauses=clauses, params=params, centers=remaining)


def _plain_name(scope: Scope) -> str:
    """The undecorated name of a scope, for composing into another scope's label."""
    if scope.city:
        return scope.city
    if scope.center:
        return scope.center
    return f"{scope.region} region" if scope.region else "all centers"


@dataclass
class ClassFilter:
    """A resolved class/course restriction, or a reason it could not be resolved."""

    # The (label, wildcard) pairs selected, in workbook order. Empty means "all nine",
    # which the class-wise breakdown needs in order to emit a column per class.
    tokens: list[tuple[str, str]] = field(default_factory=list)
    clauses: list[str] = field(default_factory=list)
    params: list[Any] = field(default_factory=list)
    clarification: str | None = None
    requested: bool = False

    @property
    def ok(self) -> bool:
        return self.clarification is None

    @property
    def labels(self) -> list[str]:
        return [label for label, _ in self.tokens]

    @property
    def label(self) -> str:
        return ", ".join(self.labels)


def _class_words(text: str) -> set[str]:
    """Words of a class request, as the labels spell them: "class 12" -> {"12th"}."""
    words = set()
    for word in text.lower().replace("-", " ").split():
        if word in {"class", "std", "standard", "grade", "ki", "ka", "ke"}:
            continue
        words.add(f"{word}th" if word.isdigit() else word)
    return words


def resolve_classes(classes: list[str] | str | None) -> ClassFilter:
    """Turn requested class names into one OR-ed ILIKE predicate.

    Matching is by the same wildcard tokens the workbook's class columns use, so a
    filtered count and the class-wise breakdown agree by construction rather than by
    two separate lists of spellings staying in step.
    """
    if isinstance(classes, str):
        # A bare string would otherwise be iterated character by character.
        classes = [classes]
    if not classes:
        return ClassFilter(tokens=list(CLASSWISE_TOKENS))

    wanted = {c.strip().lower() for c in classes if c and c.strip()}
    # "12th" means every 12th course (JEE and NEET), and "NEET" every NEET class:
    # an exact label wins, otherwise a requested word matches each label containing it.
    tokens = [t for t in CLASSWISE_TOKENS if t[0].lower() in wanted] or [
        t for t in CLASSWISE_TOKENS
        if any(_class_words(w) and _class_words(w) <= set(t[0].lower().split())
               for w in wanted)]
    if not tokens:
        valid = ", ".join(label for label, _ in CLASSWISE_TOKENS)
        return ClassFilter(clarification=(
            f"None of {classes} matched a tracked class. Valid classes: {valid}."))

    placeholders = ", ".join("?" for _ in tokens)
    return ClassFilter(
        tokens=tokens,
        clauses=[f"lower(class_course) IN ({placeholders})"],
        params=[token.lower() for _, token in tokens],
        requested=True)


def describe_filters(clauses: list[str]) -> list[str]:
    """Human-readable filter list for provenance."""
    friendly = {
        NOT_LESS: "excluding 'Less than Registration'",
        NOT_FREE: "excluding free admissions",
        ADMITTED: "enrollment status 'Admission'",
        RETAINED: "retained into this year",
        AUTOPAY: "payment mode ENACH or FlexiPay",
        LOAN: "payment mode loan",
        LUMPSUM: "fully paid without loan or auto-pay",
        ENACH: "payment mode ENACH",
        FINANCED: "loan or auto-pay mode, not cancelled",
        PAST_TOKEN: "paid beyond token (1st EMI and above)",
        PAST_1ST_EMI: "beyond 1st EMI",
        PAST_2ND_EMI: "beyond 2nd EMI",
        PAST_3RD_EMI: "beyond 3rd EMI",
        TOTAL_PAID: "payment status 'Total Paid'",
        CANCELLED: "form status 'Admission Cancelled'",
        ELIGIBLE: "eligibility 'Eligible'",
        INCOMPLETE_FORM: "not eligible: incomplete form",
        FEE_PENDING: "not eligible: fee pending",
        BOTH_PENDING: "not eligible: fee and form",
        BATCH_ALLOTTED: "batch allotted",
        NO_BATCH: "no batch allotted",
        ARPU_CHECKED: "ARPU-validated rows only",
        SENIOR: "enrolled more than 1 year",
        ACTIVE: "active students only",
        FRESH_SCHEME: "fresh schemes only (no '- R' retention scheme)",
        FRESH_SCHEME_SUFFIX: "fresh schemes only (no '- R' retention scheme)",
        PAID_OVER_3499: "fees paid > 3,499",
    }
    return [friendly.get(c, c) for c in clauses]
