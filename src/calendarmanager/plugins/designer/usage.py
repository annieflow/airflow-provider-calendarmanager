# SPDX-License-Identifier: Apache-2.0
"""
Which Dags use which timetable, for the "All timetables" tab: read from Airflow's Dag table, never by parsing Dag files.

* Saved timetables (NamedScheduleTimetable): Airflow 3.2+ records each Dag's timetable class (`timetable_type`); on
  3.0 and 3.1 the candidates are the Dags whose timetable summary has the form this timetable writes ("name: ..." or
  "name (not saved)"), each confirmed from that Dag's serialized timetable. Only candidates are read, never every Dag.
* Timetables defined in Dag code (WeekDay, ValidDay, BusinessDay): listed from `timetable_type`, so on Airflow 3.2+.

Stale Dags (whose file is gone) are left out. Callers filter the Dag ids by what the user may read.
"""

from __future__ import annotations

from typing import Any

from calendarmanager.timetables import store

NAMED_TYPE = "calendarmanager.timetables.named_schedule.NamedScheduleTimetable"
CODE_TYPES = {
    "calendarmanager.timetables.weekday.WeekDayTimetable": "WeekDayTimetable",
    "calendarmanager.timetables.validday.ValidDayTimetable": "ValidDayTimetable",
    "calendarmanager.timetables.businessday.BusinessDayTimetable": "BusinessDayTimetable",
}
NOT_SAVED = " (not saved)"


def name_in_summary(summary: str | None) -> str | None:
    """Return the timetable name a NamedScheduleTimetable summary starts with, or None."""
    if not summary:
        return None
    if summary.endswith(NOT_SAVED):
        name = summary[: -len(NOT_SAVED)]
    elif ": " in summary:
        name = summary.split(": ", 1)[0]
    else:
        return None
    return name if store.NAME_PATTERN.match(name) else None


def _serialized_name(session: Any, dag_id: str) -> str | None:
    """Return the saved timetable name in the Dag's latest serialized form, or None."""
    from airflow.models.serialized_dag import SerializedDagModel

    row = SerializedDagModel.get(dag_id, session=session)
    timetable = ((row.data or {}).get("dag") or {}).get("timetable") if row is not None else None
    if not isinstance(timetable, dict) or timetable.get("__type") != NAMED_TYPE:
        return None
    name = (timetable.get("__var") or {}).get("name")
    return name if isinstance(name, str) else None


def timetable_usage() -> dict[str, Any]:
    """{"named": {name: [dag, ...]}, "code": [dag, ...], "code_listed": bool}; a dag is {dag_id, is_paused, ...}."""
    from sqlalchemy import select

    from airflow.models.dag import DagModel

    has_type = hasattr(DagModel, "timetable_type")
    columns = [DagModel.dag_id, DagModel.timetable_summary, DagModel.is_paused]
    if has_type:
        columns.append(DagModel.timetable_type)
    named: dict[str, list[dict[str, Any]]] = {}
    code: list[dict[str, Any]] = []
    with store._own_session() as session:
        rows = session.execute(
            select(*columns).where(DagModel.is_stale.is_(False)).order_by(DagModel.dag_id)
        ).all()
        for row in rows:
            kind = getattr(row, "timetable_type", None) if has_type else None
            dag = {"dag_id": row.dag_id, "is_paused": bool(row.is_paused)}
            if kind in CODE_TYPES:
                code.append({**dag, "timetable": CODE_TYPES[kind], "summary": row.timetable_summary or ""})
                continue
            if has_type and kind != NAMED_TYPE:
                continue
            name = name_in_summary(row.timetable_summary)
            if name is None and not has_type:
                continue  # not this timetable's summary: another timetable, never read
            if name is None or not has_type:
                name = _serialized_name(
                    session, row.dag_id
                )  # confirm (3.0, 3.1) or recover an unusual summary
            if name is not None:
                named.setdefault(name, []).append(dag)
    return {"named": named, "code": code, "code_listed": has_type}
