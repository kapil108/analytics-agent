"""Synthetic sample source, selected only by DATA_SOURCE=sample.

Lets the whole app and the test suite run with no credentials and no workbook. It is
never a fallback: if a real source is configured and fails, the refresh fails, because
answering a finance question with invented numbers is worse than declining.

The tabs are shaped like the real "South AP&TS Report" workbook — same header text,
including the year-stamped `ayNN_enrollment_status` columns and the hand-typed target
headers ("Adm traget", "Retaintion Target") — so the sample exercises the same header
aliasing and region derivation the real workbook needs. Values and proportions follow
the AY27 dump so metrics come out non-degenerate.
"""
from __future__ import annotations

import datetime as dt
import random
from typing import Any

from ...core.config import settings
from ..schema import (CLASSES, ELIGIBILITY_STATUSES, FORM_STATUSES, PAYMENT_MILESTONES,
                      REGIONS_CENTERS, STREAMS, TABLE_CURRENT, TABLE_LAST,
                      TABLE_MONTHLY_TARGETS, TABLE_REREG, TABLE_TARGETS, TABLE_WALKINS)
from .base import SheetSource, TableRead

_YY = settings.academic_year % 100

# The AY dump header, as the workbook spells it. `{this}` / `{next}` are year stamps.
_DUMP_HEADER = [
    "regno", "student_name", "stream", "class_course", "newscheme", "enrolled_years",
    "joining_date", "acad_year", "center", "admission_mode", "source_name",
    "form_status", "school_name", "fees_amt", "% Discount", "fees_paid", "balance",
    "arpu", "% Paid", "% Bal", "newpayment_checks", "eligibility_status",
    "batch_preference", "batch", "first_amount_paid", "app_access_status",
    "rfid_status", "inventory_status", "status", "pin_code", "year", "month",
    "board_name", "ep_status", "free_admission", "constypename", "arpu_check", "day",
    "{this}_enrollment_status", "vp_ps_regular_schemes", "due_date_2", "due_date_3",
    "due_date_4", "{next}_enrollment_status", "Month",
]

# A few centers per region keep the sample small while still covering every region.
_CENTERS = {
    "South": ["Bengaluru - Banaswadi Vidyapeeth", "Bengaluru - JP Nagar Vidyapeeth",
              "Bengaluru - RajajiNagar Vidyapeeth", "Chennai - Annanagar Vidyapeeth",
              "Chennai - Medavakkam Vidyapeeth", "Mysore Vidyapeeth"],
    "AP & TS": ["Vijayawada Vidyapeeth", "Vizag Vidyapeeth",
                "Hyderabad - Kukatpally Vidyapeeth", "Hyderabad - Madhapur Vidyapeeth"],
    "Maharashtra": ["Pune - FC Road Vidyapeeth", "Pune - Hadapsar Vidyapeeth",
                    "Pune - Pimpri Vidyapeeth", "Mumbai - Panvel Vidyapeeth",
                    "Mumbai - Kalyan Vidyapeeth", "Dombivali Kalyan Tuition Center",
                    "Nagpur Vidyapeeth"],
}
_CENTER_LIST = [c for cs in _CENTERS.values() for c in cs]
assert all(any(c in cs for cs in REGIONS_CENTERS.values()) for c in _CENTER_LIST)

_STREAM_OF = {"8th": "BOARD_EXAM", "9th": "BOARD_EXAM", "10th": "BOARD_EXAM",
              "11th JEE": "IIT-JEE", "12th JEE": "IIT-JEE", "Dropper JEE": "IIT-JEE",
              "11th NEET": "NEET", "12th NEET": "NEET", "Dropper NEET": "NEET"}
_CONCESSIONS = ["", "RBH_Discreationary_Discount", "NSAT API", "EBD discount 20{yy}",
                "Retention Student 20{yy}", "Early bird discount 50%", "SAT_DISCOUNT"]


def _dump_rows(year: int, start: dt.date, end: dt.date, count: int, seed: int,
               retained_share: float) -> list[list[Any]]:
    rng = random.Random(seed)
    span = (end - start).days
    rows: list[list[Any]] = []
    for i in range(count):
        center = rng.choice(_CENTER_LIST)
        cls = rng.choices(CLASSES, weights=[2, 12, 30, 25, 11, 9, 5, 2, 4])[0]
        joined = start + dt.timedelta(days=rng.randint(0, span))
        free = rng.random() < 0.01
        milestone = rng.choices(PAYMENT_MILESTONES, weights=[3, 25, 40, 8, 7, 6, 1, 10])[0]
        fees_amt = round(rng.uniform(40000, 260000), 2)
        if free:
            fees_paid = 0.0
        elif milestone == "Less than Token":
            fees_paid = float(rng.randint(0, 4999))
        elif milestone in ("Token Only", "Paid btw Token & 1st EMI"):
            fees_paid = float(rng.choice([5000, 10000, 15000, 20000, 25000]))
        else:
            frac = {"1st EMI Paid": 0.3, "2nd EMI Paid": 0.5, "3rd EMI Paid": 0.7,
                    "4th EMI Paid": 0.88, "Total Paid": 1.0}[milestone]
            fees_paid = round(fees_amt * frac, 2)
        if milestone == "Less than Token" and rng.random() < 0.5:
            enrollment = "Less than Registration"
        elif milestone in ("Token Only", "Paid btw Token & 1st EMI", "Less than Token"):
            enrollment = "Registration Only"
        else:
            enrollment = "Admission"
        scheme_tag = " - R" if rng.random() < 0.3 else " - P"
        discount = round(rng.uniform(0, 60), 2)
        rows.append([
            23_000_000 + seed * 100_000 + i,                     # regno
            f"Student {i}",                                      # student_name
            _STREAM_OF[cls],
            cls,
            f"Vidyapeeth {cls} {year + 1} {center.split(' - ')[-1]}{scheme_tag}",
            float(rng.choices([1, 2], weights=[65, 35])[0]),
            dt.datetime.combine(joined, dt.time()),
            f"AY{year % 100}",
            center,
            rng.choices(["Offline", "Online"], weights=[94, 6])[0],
            f"PW{rng.randint(10000, 39999)}",
            rng.choices(FORM_STATUSES, weights=[30, 10, 50, 7, 3])[0],
            "Some School",
            fees_amt,
            discount,
            fees_paid,
            round(fees_amt - fees_paid, 2),
            round(fees_amt * (1 - discount / 100), 2),            # arpu
            round(100 * fees_paid / fees_amt, 2),
            round(100 - 100 * fees_paid / fees_amt, 2),
            milestone,
            rng.choices(ELIGIBILITY_STATUSES, weights=[20, 25, 50, 5])[0],
            rng.choice(["Morning", "Evening", "Any", None]),
            "No Batch" if rng.random() < 0.6 else f"32-LJ{rng.randint(100, 999)}MA",
            fees_paid,
            "Batch Not Allotted",
            rng.choice(["Mapped", "Not Mapped"]),
            rng.choice(["Given", "Not Given"]),
            rng.choices(["Active", "Inactive"], weights=[99, 1])[0],
            None,
            float(joined.year),
            float(joined.month),
            rng.choice(["CBSE", "State Board", "ICSE", None]),
            rng.choices(["", "ENACH", "LOAN", "FlexiPay_Completed", "FlexiPay_Cancelled",
                         "READY_FOR_DISBURSAL"], weights=[80, 12, 3, 3, 1, 1])[0] or None,
            free,
            rng.choice(_CONCESSIONS).format(yy=year % 100) or None,
            "Yes" if rng.random() < 0.99 else "No",
            float(joined.day),
            enrollment,
            True,
            None, None, None,
            "Retained" if rng.random() < retained_share else None,
            joined.strftime("%b"),
        ])
    return rows


def _header(year: int) -> list[str]:
    this, nxt = f"ay{year % 100}", f"ay{(year % 100) + 1}"
    return [h.format(this=this, next=nxt) for h in _DUMP_HEADER]


def _targets(current: list[list[Any]], seed: int) -> list[list[Any]]:
    """Summary-shaped targets, sized off achieved volume, followed by a TOTAL row and an
    unrelated section — so the loader's stop-at-TOTAL rule is exercised."""
    rng = random.Random(seed)
    per_center: dict[str, int] = {}
    for r in current:
        per_center[r[8]] = per_center.get(r[8], 0) + 1
    rows: list[list[Any]] = []
    for center in _CENTER_LIST:
        n = per_center.get(center, 0)
        reg, adm, ret = int(n * rng.uniform(1.2, 2)), int(n * rng.uniform(0.8, 1.5)), \
            int(n * rng.uniform(0.1, 0.3))
        rows.append([center, reg, None, None, adm, None, None, ret, None, None,
                     adm + ret])
    rows.append(["TOTAL", None, None, None, None, None, None, None, None, None, None])
    rows.append([None] * 11)
    rows.append(["center", "today target", "December Targets", None, None, None, None,
                 None, None, None, None])
    return rows


def _monthly_targets(seed: int) -> list[list[Any]]:
    rng = random.Random(seed)
    rows = [[c, None, float(rng.choice([30, 40, 50, 60])), None, None, None, None, None]
            for c in _CENTER_LIST]
    rows.append(["Total", None, None, None, None, None, None, None])
    return rows


def _walkins(current: list[list[Any]], seed: int) -> list[list[Any]]:
    rng = random.Random(seed)
    rows = []
    for i in range(len(current) * 3):
        d = current[rng.randrange(len(current))][6]
        rows.append([f"ENQ{seed}{i:06d}", d, rng.choice(CLASSES),
                     rng.choice(_CENTER_LIST), f"Visitor {i}", "counsellor",
                     d.strftime("%b"), float(d.year), None])
    return rows


def _rereg(last: list[list[Any]], current_start: dt.date, current_end: dt.date,
           seed: int) -> list[list[Any]]:
    rng = random.Random(seed)
    span = (current_end - current_start).days
    rows = []
    for r in last:
        if r[43] != "Retained":
            continue
        new_jd = current_start + dt.timedelta(days=rng.randint(0, span))
        rows.append([r[0], r[3], r[8], None, r[7], r[5], r[6], "VP", None, r[34], True,
                     None, r[11], r[20], r[3], r[0] + 500_000, r[3], r[17], "Yes",
                     dt.datetime.combine(new_jd, dt.time()), None, "VP", None, r[8],
                     None])
    return rows


_REREG_HEADER = ["regno", "primary_class_course", "center", "region", "acad_year",
                 "enrolled_years", "joining_date", "vertical", "new_program",
                 "free_admission", "vp_ps_regular_schemes", "flag", "form_status",
                 "newpayment_checks", "ay26_class", "new_regno", "new_class", "new_arpu",
                 "new_arpu_check", "new_jd", "new_payment_type", "new_vertical",
                 "new_region", "new_center", "comment"]


class SampleSource(SheetSource):
    name = "sample"

    def __init__(self, current_rows: int = 3000, last_rows: int = 6000) -> None:
        year = settings.academic_year
        cur_start, cur_end = dt.date(year - 1, 9, 10), dt.date(year - 1, 12, 19)
        last_start, last_end = dt.date(year - 2, 8, 31), dt.date(year - 1, 10, 30)
        current = _dump_rows(year, cur_start, cur_end, current_rows, seed=_YY,
                             retained_share=0.0)
        last = _dump_rows(year - 1, last_start, last_end, last_rows, seed=_YY - 1,
                          retained_share=0.12)
        self._tables = {
            TABLE_CURRENT: (_header(year), current),
            TABLE_LAST: (_header(year - 1), last),
            TABLE_TARGETS: (["center", "YTD reg target(1.2x)", "Registration", "% ach",
                             "Adm traget     (1x)", "Adm Done", "% ach",
                             "Retaintion Target", "Retaintion", "%ach",
                             "Target Total Fresh Adm + Retaintion"],
                            _targets(current, seed=99)),
            TABLE_MONTHLY_TARGETS: (["center", "today target", "December Targets",
                                     "Achived", "Pending", "DRR", "2nd EMI Target",
                                     "3rd EMI target"], _monthly_targets(seed=98)),
            TABLE_WALKINS: (["enquiry_number", "enquiry_date", "course", "branch", "name",
                             "user", "month", "year", "phone_no"],
                            _walkins(current, seed=97)),
            TABLE_REREG: (_REREG_HEADER, _rereg(last, cur_start, cur_end, seed=96)),
        }

    def read_table(self, table: str) -> TableRead | None:
        entry = self._tables.get(table)
        if entry is None:
            return None
        header, rows = entry
        return TableRead(header=header, windows=[rows], tab=f"sample:{table}")
