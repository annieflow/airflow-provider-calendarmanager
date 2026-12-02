# SPDX-License-Identifier: Apache-2.0
"""
The Airflow plugin: the four timetables, and the Timetable designer page (its FastAPI app and React bundle).

Registered by the installed provider (`plugins` in provider.yaml, and the `airflow.plugins` entry point). Every
Airflow component loads it, but only the API server reads
`fastapi_apps` and `react_apps`: they are built on first access, so the scheduler, Dag processor, triggerer and workers
never import FastAPI or build the page's app.
Note: does not hot-reload, so code changes need a restart; saved schedules and holidays are data and need none.
"""

from __future__ import annotations

import logging
from typing import Any, ClassVar

from airflow.plugins_manager import AirflowPlugin
from calendarmanager.timetables.businessday import BusinessDayTimetable
from calendarmanager.timetables.named_schedule import NamedScheduleTimetable
from calendarmanager.timetables.validday import ValidDayTimetable
from calendarmanager.timetables.weekday import WeekDayTimetable

log = logging.getLogger(__name__)


class _DesignerPage:
    """A class attribute that imports the designer page the first time Airflow reads it (API server only)."""

    _loaded: ClassVar[dict[str, list]] = {}  # shared by both attributes: the page is built once

    def __init__(self, attribute: str):
        self.attribute = attribute

    def __get__(self, instance: Any, owner: type) -> list:
        if not self._loaded:
            try:  # the page must never keep the timetables from loading
                from calendarmanager.plugins.designer import FASTAPI_APPS, REACT_APPS

                self._loaded.update(FASTAPI_APPS=FASTAPI_APPS, REACT_APPS=REACT_APPS)
            except Exception:  # pragma: no cover
                log.exception("The Timetable designer page could not be loaded; the timetables still work.")
                self._loaded.update(FASTAPI_APPS=[], REACT_APPS=[])
        return self._loaded[self.attribute]


class TimetableDesignerPlugin(AirflowPlugin):
    """Register the timetables and the Timetable designer page."""

    name = "Timetable designer"
    timetables = [ValidDayTimetable, WeekDayTimetable, BusinessDayTimetable, NamedScheduleTimetable]
    fastapi_apps = _DesignerPage("FASTAPI_APPS")
    react_apps = _DesignerPage("REACT_APPS")  # Airflow 3.1+; ignored by 3.0
