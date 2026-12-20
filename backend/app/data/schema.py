"""Canonical typed schema shared by ingestion and analytics.

Column names, target SQL types, PII columns and required columns live here so the
whole codebase has a single source of truth for "what the data looks like".

The source is the "South AP&TS Report" workbook. Its raw dumps are one tab per academic
year (`AY27` this year, `AY26` last year), each carrying ~45 columns matched by header
name, never by position: the two tabs already disagree on column order (AY27 inserted
`total_refund` at R, where AY26 has `arpu`).

Nothing in here names a specific year. ACADEMIC_YEAR in the config decides which tabs
are read and how the year-stamped headers (`ay27_enrollment_status`) are mapped, so a
new session is a config change, not a code change.
"""
from __future__ import annotations

import re

from ..core.config import settings

# ---------- table names inside DuckDB (lowercase, code-friendly, year-free) ----------
TABLE_CURRENT = "current_year"          # this academic year's dump (tab AY27)
TABLE_LAST = "last_year"                # last academic year's dump (tab AY26): retention
TABLE_TARGETS = "targets"               # Summary tab, top block: YTD per-center targets
TABLE_MONTHLY_TARGETS = "monthly_targets"  # BH INPUT tab: this month's targets
TABLE_WALKINS = "walkins"               # walkins tab: enquiries, for walk-in conversion
TABLE_REREG = "reregistration"          # Reregistration tab: last-year students re-joining

ANALYTICS_TABLES = (TABLE_CURRENT, TABLE_LAST, TABLE_TARGETS, TABLE_MONTHLY_TARGETS,
                    TABLE_WALKINS, TABLE_REREG)

# Tables that are no longer produced. Dropped on refresh so the explorer cannot query
# a stale copy left behind by an earlier layout.
OBSOLETE_TABLES = ("rd26", "rd25", "finance_dump")

ACADEMIC_YEAR = settings.academic_year          # e.g. 2027
_YY = ACADEMIC_YEAR % 100                       # 27
CURRENT_AY = f"AY{_YY}"                          # "AY27"
LAST_AY = f"AY{_YY - 1}"                         # "AY26"

TABLE_LABELS = {
    TABLE_CURRENT: f"{CURRENT_AY} admissions dump",
    TABLE_LAST: f"{LAST_AY} admissions dump",
    TABLE_TARGETS: "Summary targets",
    TABLE_MONTHLY_TARGETS: "BH INPUT monthly targets",
    TABLE_WALKINS: "walk-in enquiries",
    TABLE_REREG: "re-registrations",
}

# Which config setting names the source tab for each table.
TABLE_TAB_SETTING = {
    TABLE_CURRENT: "tab_current",
    TABLE_LAST: "tab_last",
    TABLE_TARGETS: "tab_targets",
    TABLE_MONTHLY_TARGETS: "tab_monthly_targets",
    TABLE_WALKINS: "tab_walkins",
    TABLE_REREG: "tab_reregistration",
}

# The target tabs are dashboards, not dumps: a table of centers ends at its TOTAL row
# and other sections follow below it. Rows are read until this column is blank or
# says TOTAL.
STOP_AT_BLANK = {TABLE_TARGETS: "center", TABLE_MONTHLY_TARGETS: "center"}

# ---------- column types ----------
# VARCHAR    — text, kept verbatim
# IDENTIFIER — numeric-looking code that must stay text (no 2.35e7, no lost zeros)
# INTEGER / DOUBLE / DATE / BOOLEAN — cast, so queries never re-parse
VARCHAR = "VARCHAR"
IDENTIFIER = "IDENTIFIER"
INTEGER = "INTEGER"
DOUBLE = "DOUBLE"
DATE = "DATE"
BOOLEAN = "BOOLEAN"

# The AY dumps, after header aliasing. Column letters are the AY27 tab's.
DUMP_COLUMN_TYPES: dict[str, str] = {
    "region": VARCHAR,              # not in the tab — derived from center at load
    "regno": IDENTIFIER,            # A
    "student_name": VARCHAR,        # B — PII
    "stream": VARCHAR,              # C  IIT-JEE / NEET / KCET / BOARD_EXAM
    "class_course": VARCHAR,        # D
    "newscheme": VARCHAR,           # E  scheme name; "- R" marks a retention scheme
    "enrolled_years": INTEGER,      # F
    "joining_date": DATE,           # G
    "acad_year": VARCHAR,           # H
    "center": VARCHAR,              # I
    "admission_mode": VARCHAR,      # J
    "source_name": VARCHAR,         # K
    "form_status": VARCHAR,         # L
    "school_name": VARCHAR,         # M — PII
    "fees_amt": DOUBLE,             # N
    "pct_discount": DOUBLE,         # O  "% Discount"
    "fees_paid": DOUBLE,            # P
    "balance": DOUBLE,              # Q
    "total_refund": DOUBLE,         # R (AY27 only)
    "pct_paid": DOUBLE,             # S  "% Paid"
    "pct_balance": DOUBLE,          # T  "% Bal"
    "newpayment_checks": VARCHAR,   # U  payment milestone
    "eligibility_status": VARCHAR,  # V
    "batch_preference": VARCHAR,    # W
    "batch": VARCHAR,               # X
    "first_amount_paid": DOUBLE,    # Y
    "app_access_status": VARCHAR,   # Z
    "rfid_status": VARCHAR,         # AA
    "inventory_status": VARCHAR,    # AB
    "status": VARCHAR,              # AC
    "pin_code": IDENTIFIER,         # AD — PII
    "year": INTEGER,                # AE  joining year
    "month": INTEGER,               # AF  joining month
    "board_name": VARCHAR,          # AG
    "ep_status": VARCHAR,           # AH  payment mode: ENACH / LOAN / FlexiPay_* ...
    "free_admission": BOOLEAN,      # AI
    "constypename": VARCHAR,        # AJ  discount / concession type
    "arpu_check": VARCHAR,          # AK
    "day": INTEGER,                 # AL
    "enrollment_status": VARCHAR,   # AM  "ay27_enrollment_status" — Admission /
                                    #     Registration Only / Less than Registration
    "vp_ps_regular_schemes": BOOLEAN,  # AN
    "due_date_2": DATE,             # AO
    "due_date_3": DATE,             # AP
    "due_date_4": DATE,             # AQ
    "retained_status": VARCHAR,     # AY26!AR "ay27_enrollment_status" — "Retained"
    "arpu": DOUBLE,                 # AY26!R, AY27!AU
}

TARGETS_COLUMN_TYPES: dict[str, str] = {
    "region": VARCHAR,              # derived from center
    "center": VARCHAR,              # Summary!A
    "reg_target": INTEGER,          # Summary!B "YTD reg target(1.2x)"
    "adm_target": INTEGER,          # Summary!E "Adm traget (1x)"
    "retention_target": INTEGER,    # Summary!H "Retaintion Target"
    "total_target": INTEGER,        # Summary!K "Target Total Fresh Adm + Retaintion"
}

MONTHLY_TARGETS_COLUMN_TYPES: dict[str, str] = {
    "region": VARCHAR,              # derived from center
    "center": VARCHAR,              # BH INPUT!A
    "daily_target": INTEGER,        # BH INPUT!B "today target"
    "monthly_target": INTEGER,      # BH INPUT!C "<Month> Targets"
    "emi2_target": INTEGER,         # BH INPUT!O "2nd EMI Target"
    "emi3_target": INTEGER,         # BH INPUT!R "3rd EMI target"
}

WALKINS_COLUMN_TYPES: dict[str, str] = {
    "region": VARCHAR,              # derived from center
    "enquiry_number": IDENTIFIER,
    "enquiry_date": DATE,
    "course": VARCHAR,
    "center": VARCHAR,              # "branch" in the tab
    "name": VARCHAR,                # PII
    "user": VARCHAR,
    "month": VARCHAR,
    "year": INTEGER,
    "phone_no": IDENTIFIER,         # PII
}

REREG_COLUMN_TYPES: dict[str, str] = {
    "regno": IDENTIFIER,
    "region": VARCHAR,
    "center": VARCHAR,
    "enrolled_years": INTEGER,
    "joining_date": DATE,
    "free_admission": BOOLEAN,
    "vp_ps_regular_schemes": BOOLEAN,
    "new_regno": IDENTIFIER,
    "new_arpu": DOUBLE,
    "new_jd": DATE,                 # re-registration date
}

TABLE_COLUMN_TYPES: dict[str, dict[str, str]] = {
    TABLE_CURRENT: DUMP_COLUMN_TYPES,
    TABLE_LAST: DUMP_COLUMN_TYPES,
    TABLE_TARGETS: TARGETS_COLUMN_TYPES,
    TABLE_MONTHLY_TARGETS: MONTHLY_TARGETS_COLUMN_TYPES,
    TABLE_WALKINS: WALKINS_COLUMN_TYPES,
    TABLE_REREG: REREG_COLUMN_TYPES,
}

# Columns the analytics functions cannot work without. A table missing any of these
# is reported unavailable rather than silently producing wrong numbers.
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    TABLE_CURRENT: (
        "region", "center", "stream", "class_course", "newscheme", "joining_date",
        "enrollment_status", "free_admission", "newpayment_checks",
        "eligibility_status", "form_status", "batch", "ep_status", "arpu",
        "arpu_check", "pct_discount", "fees_amt", "fees_paid", "status",
    ),
    TABLE_LAST: (
        "region", "center", "joining_date", "newscheme", "enrollment_status",
        "free_admission", "retained_status",
    ),
    TABLE_TARGETS: ("region", "center"),
    TABLE_MONTHLY_TARGETS: ("region", "center", "monthly_target"),
    TABLE_WALKINS: ("region", "center", "enquiry_number", "enquiry_date"),
    TABLE_REREG: ("new_regno", "new_jd"),
}

# PII columns — masked in any user-facing output and never projectable by the explorer.
PII_COLUMNS = {"student_name", "regno", "new_regno", "school_name", "pin_code", "name",
               "phone_no"}


# ---------- header aliasing ----------
# Applied to the normalised header before anything else, so the analytics layer only
# ever sees the canonical names above.

_SHARED_ALIASES = {
    "discount": "pct_discount",     # "% Discount"
    "paid": "pct_paid",             # "% Paid"
    "bal": "pct_balance",           # "% Bal"
}


def _year_aliases(table: str) -> dict[str, str]:
    """The dumps stamp the enrollment-status header with a year.

    In this year's tab `ay27_enrollment_status` is the student's status. Last year's tab
    carries its own `ay26_enrollment_status` plus `ay27_enrollment_status`, which says
    whether that student was retained into this year.
    """
    if table == TABLE_CURRENT:
        return {f"ay{_YY}_enrollment_status": "enrollment_status"}
    if table == TABLE_LAST:
        return {f"ay{_YY - 1}_enrollment_status": "enrollment_status",
                f"ay{_YY}_enrollment_status": "retained_status"}
    return {}


# Dashboard headers are hand-typed ("Adm traget", "Retaintion"), so they match loosely.
_PATTERN_ALIASES: dict[str, tuple[tuple[re.Pattern[str], str], ...]] = {
    TABLE_TARGETS: (
        (re.compile(r"^(ytd_)?reg\w*_target"), "reg_target"),
        (re.compile(r"^adm\w*_t\w*get"), "adm_target"),
        (re.compile(r"^retai?n?t?ion_target"), "retention_target"),
        (re.compile(r"^target_total"), "total_target"),
    ),
    TABLE_MONTHLY_TARGETS: (
        (re.compile(r"^today_target$"), "daily_target"),
        (re.compile(r"^[a-z]+_targets?$"), "monthly_target"),   # "December Targets"
        (re.compile(r"^c_2nd_emi_target$"), "emi2_target"),
        (re.compile(r"^c_3rd_emi_target$"), "emi3_target"),
    ),
    TABLE_WALKINS: ((re.compile(r"^branch$"), "center"),),
}


def canonical_column(table: str, name: str) -> str:
    """Map one normalised header to its canonical column name."""
    if not name:
        return name
    exact = {**_SHARED_ALIASES, **_year_aliases(table)}
    if name in exact:
        return exact[name]
    for pattern, target in _PATTERN_ALIASES.get(table, ()):
        if pattern.search(name):
            return target
    return name


# ---------- reference values ----------
REGIONS_CENTERS: dict[str, list[str]] = {
    "AP & TS": [
        "Hyderabad - AS RAO NAGAR Vidyapeeth", "Hyderabad - Chanda Nagar Vidyapeeth",
        "Hyderabad - Habsiguda Vidyapeeth", "Hyderabad - Kothapet Vidyapeeth",
        "Hyderabad - Kukatpally Vidyapeeth", "Hyderabad - Madhapur Vidyapeeth",
        "Hyderabad - Manikonda Vidyapeeth", "Hyderabad - Nallagandla Vidyapeeth",
        "Hyderabad - Shaikpet Vidyapeeth", "Hyderabad - Suchitra Vidyapeeth",
        "Vijayawada Vidyapeeth", "Vizag Vidyapeeth", "Warangal Vidyapeeth",
    ],
    "Maharashtra": [
        "Akola Vidyapeeth", "Chhatrapati Sambhajinagar Vidyapeeth",
        "Dombivali Kalyan Tuition Center", "Goa - Madgaon Vidyapeeth",
        "Goa - Panjim Vidyapeeth", "Latur Vidyapeeth", "Mumbai - Andheri Vidyapeeth",
        "Mumbai - Borivali Vidyapeeth", "Mumbai - Chembur Vidyapeeth",
        "Mumbai - Ghatkopar Vidyapeeth", "Mumbai - Kalyan Vidyapeeth",
        "Mumbai - Kharghar Vidyapeeth", "Mumbai - Nerul Vidyapeeth",
        "Mumbai - Panvel Vidyapeeth", "Mumbai - Thane Vidyapeeth",
        "Mumbai - Virar Vidyapeeth", "Nagpur - Wardhman Nagar Tuition Center",
        "Nagpur Vidyapeeth", "Nagpur Vidyapeeth (Residential Program)",
        "Nanded Vidyapeeth", "Nashik Vidyapeeth", "Pune - FC Road Vidyapeeth",
        "Pune - Hadapsar Vidyapeeth", "Pune - NalStop Vidyapeeth",
        "Pune - Pimple Saudagar Tuition Center", "Pune - Pimpri Vidyapeeth",
        "Pune - Viman Nagar Vidyapeeth",
    ],
    "South": [
        "Bengaluru - Banaswadi Vidyapeeth", "Bengaluru - HSR layout Vidyapeeth",
        "Bengaluru - JP Nagar Vidyapeeth", "Bengaluru - RR Nagar Vidyapeeth",
        "Bengaluru - RajajiNagar Vidyapeeth", "Bengaluru - Whitefield Vidyapeeth",
        "Bengaluru - Yelahanka Vidyapeeth", "Chennai - Adyar Gandhi Nagar Vidyapeeth",
        "Chennai - Annanagar Vidyapeeth", "Chennai - Ashok Nagar Vidyapeeth",
        "Chennai - Medavakkam Vidyapeeth", "Coimbatore Vidyapeeth", "Mysore Vidyapeeth",
        "Pondicherry Vidyapeeth",
    ],
}

# A center the map does not know still loads, under this region, and is logged.
UNMAPPED_REGION = "Unmapped"

# The class columns of the workbook's class-wise table (Summary row 234). Matched
# exactly, as COUNTIFS does: "NEET Crash Course" is not one of them, so the class
# breakdown does not sum to the registration total.
CLASSES = ["8th", "9th", "10th", "11th JEE", "11th NEET", "12th JEE", "12th NEET",
           "Dropper JEE", "Dropper NEET"]

# (label, value) pairs; kept as pairs so the class filter and the breakdown share one list.
CLASSWISE_TOKENS: tuple[tuple[str, str], ...] = tuple((c, c) for c in CLASSES)

# Stream_Wise_Data columns.
STREAMS = ["IIT-JEE", "NEET", "KCET", "BOARD_EXAM"]

# Observed newpayment_checks values. Three contain "Token", which is why the token
# exclusion is a substring match and not equality with "Token Only".
PAYMENT_MILESTONES = ["Less than Token", "Token Only", "Paid btw Token & 1st EMI",
                      "1st EMI Paid", "2nd EMI Paid", "3rd EMI Paid", "4th EMI Paid",
                      "Total Paid"]

EP_STATUSES = ["", "ENACH", "LOAN", "FlexiPay_Completed", "FlexiPay_Cancelled",
               "READY_FOR_DISBURSAL", "Loan_Cancelled"]

ELIGIBILITY_STATUSES = ["Eligible", "Not Eligible: Fee Pending",
                        "Not Eligible: Both Fee & Form Incomplete",
                        "Not Eligible:       Incomplete Form"]

FORM_STATUSES = ["Completed", "Stage 0", "Stage 1", "Stage 2", "Admission Cancelled"]

ENROLLMENT_STATUSES = ["Admission", "Registration Only", "Less than Registration"]

_NON_WORD = re.compile(r"[^a-z0-9]+")


def normalize_header(raw: object) -> str:
    """Map a sheet header cell to a snake_case SQL-safe column name.

    "Fees Paid" -> fees_paid, "VP/PS Regular Schemes" -> vp_ps_regular_schemes.
    """
    text = "" if raw is None else str(raw)
    slug = _NON_WORD.sub("_", text.strip().lower()).strip("_")
    if not slug:
        return ""
    if slug[0].isdigit():
        slug = f"c_{slug}"
    return slug


def column_type(table: str, column: str) -> str:
    """Declared type for a column, defaulting to VARCHAR for unknown extras."""
    return TABLE_COLUMN_TYPES.get(table, {}).get(column, VARCHAR)


def region_for(center: str | None) -> str:
    """Region of a center, matched case-insensitively ("pondicherry Vidyapeeth")."""
    if not center:
        return UNMAPPED_REGION
    return _CENTER_REGION.get(center.strip().lower(), UNMAPPED_REGION)


_CENTER_REGION = {c.lower(): r for r, cs in REGIONS_CENTERS.items() for c in cs}
