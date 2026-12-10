# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from calendarmanager.models.base import Base, calendarmanager_metadata

__all__ = ["Base", "HolidayModel", "ScheduleModel", "calendarmanager_metadata"]

# A picked-days schedule can hold thousands of dates: more than MySQL's 64 KB TEXT.
LongText = Text().with_variant(MEDIUMTEXT(), "mysql")


class ScheduleModel(Base):
    """A schedule saved on the Timetable designer page: one row per name."""

    __tablename__ = "calendarmanager_schedule"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    observe_dst: Mapped[bool] = mapped_column(Boolean, nullable=False)
    skip_holidays: Mapped[bool] = mapped_column(Boolean, nullable=False)
    # This schedule's own holidays: a JSON list of {name, rule}. NULL means it has none of its own and uses the shared list.
    holidays: Mapped[str | None] = mapped_column(Text, nullable=True)
    times: Mapped[str] = mapped_column(Text, nullable=False)  # JSON list of "HH:MM"
    business_hours: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON object, or null
    rule: Mapped[str] = mapped_column(LongText, nullable=False)  # JSON object
    updated_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_by: Mapped[str] = mapped_column(String(500), nullable=False)


class HolidayModel(Base):
    """One holiday rule of the holiday list; ``position`` keeps the order the list was saved in."""

    __tablename__ = "calendarmanager_holiday"

    position: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    rule: Mapped[str] = mapped_column(Text, nullable=False)  # JSON object
