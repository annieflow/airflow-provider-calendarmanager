# SPDX-License-Identifier: Apache-2.0
"""
The Hebrew calendar, calculated exactly (arithmetical rules, no observation), for generating the static tables.

Not used at runtime. Month numbers follow the usual civil-to-religious convention: Nisan is 1 and Tishri is 7, and a
Hebrew year starts at Tishri. Day numbers are proleptic Gregorian ordinals (``datetime.date.toordinal``), so year 1
January 1 is day 1.
"""

from __future__ import annotations

import datetime

HEBREW_EPOCH = -1373427  # the Gregorian ordinal of 1 Tishri of Hebrew year 1

NISAN, TISHRI = 1, 7


def is_leap_year(year: int) -> bool:
    return (7 * year + 1) % 19 < 7


def last_month_of_year(year: int) -> int:
    return 13 if is_leap_year(year) else 12


def _elapsed_days(year: int) -> int:
    months = (235 * year - 234) // 19
    parts = 12084 + 13753 * months
    days = 29 * months + parts // 25920
    return days + 1 if (3 * (days + 1)) % 7 < 3 else days


def _new_year_delay(year: int) -> int:
    before, this, after = _elapsed_days(year - 1), _elapsed_days(year), _elapsed_days(year + 1)
    if after - this == 356:
        return 2
    if this - before == 382:
        return 1
    return 0


def new_year(year: int) -> int:
    """Return the day number of 1 Tishri of a Hebrew year."""
    return HEBREW_EPOCH + _elapsed_days(year) + _new_year_delay(year)


def days_in_year(year: int) -> int:
    return new_year(year + 1) - new_year(year)


def last_day_of_month(year: int, month: int) -> int:
    length = days_in_year(year)
    if month in (2, 4, 6, 10, 13) or (month == 12 and not is_leap_year(year)):
        return 29
    if month == 8 and length not in (355, 385):  # Marheshvan is long only in a "complete" year
        return 29
    if month == 9 and length in (353, 383):  # Kislev is short in a "deficient" year
        return 29
    return 30


def to_ordinal(year: int, month: int, day: int) -> int:
    """Return the day number of a Hebrew date."""
    total = new_year(year) + day - 1
    if month < TISHRI:
        total += sum(last_day_of_month(year, m) for m in range(TISHRI, last_month_of_year(year) + 1))
        total += sum(last_day_of_month(year, m) for m in range(NISAN, month))
    else:
        total += sum(last_day_of_month(year, m) for m in range(TISHRI, month))
    return total


def to_date(year: int, month: int, day: int) -> datetime.date:
    return datetime.date.fromordinal(to_ordinal(year, month, day))


def gregorian_dates(month: int, day: int, offset: int, year: int) -> list[datetime.date]:
    """Return the days in Gregorian `year` that fall on Hebrew month/day (plus `offset` days), 0 to 2 of them."""
    found = []
    for hebrew_year in (year + 3760, year + 3761):
        if month == 13 and not is_leap_year(hebrew_year):
            continue
        if day > last_day_of_month(hebrew_year, month):
            continue
        moved = to_date(hebrew_year, month, day) + datetime.timedelta(days=offset)
        if moved.year == year:
            found.append(moved)
    return found
