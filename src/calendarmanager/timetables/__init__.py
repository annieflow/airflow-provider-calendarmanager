# SPDX-License-Identifier: Apache-2.0
"""
Timetables of the Calendar Manager provider.

The provider's timetables: WeekDayTimetable, ValidDayTimetable and BusinessDayTimetable (days of the week, days of a
period, n-th business day), and NamedScheduleTimetable (a schedule saved on the Timetable designer page, used by name).
All take any time zone and whether to observe daylight saving time, and are safe at clock changes and against the
scheduler / Dag-processor race.

This package imports nothing until it is used: a Dag file that imports `calendarmanager.timetables.named_schedule` loads only the
timetable code, not the designer page (FastAPI) or pandas (needed by BusinessDayTimetable only). The Airflow plugin is
in `calendarmanager.plugins.timetable_designer`.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # for type checkers and editors only: nothing is imported at run time until used
    from calendarmanager.timetables.businessday import BusinessDayTimetable
    from calendarmanager.timetables.named_schedule import NamedScheduleTimetable
    from calendarmanager.timetables.validday import ValidDayTimetable
    from calendarmanager.timetables.weekday import WeekDayTimetable

_EXPORTS = {
    "WeekDayTimetable": "calendarmanager.timetables.weekday",
    "ValidDayTimetable": "calendarmanager.timetables.validday",
    "BusinessDayTimetable": "calendarmanager.timetables.businessday",
    "NamedScheduleTimetable": "calendarmanager.timetables.named_schedule",
}

__all__ = ["BusinessDayTimetable", "NamedScheduleTimetable", "ValidDayTimetable", "WeekDayTimetable"]


def __getattr__(name: str) -> Any:
    """`from ...timetables import WeekDayTimetable` imports that module only when asked."""
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_EXPORTS))
