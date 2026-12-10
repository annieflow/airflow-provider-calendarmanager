# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from pathlib import Path

from calendarmanager.models.tables import calendarmanager_metadata
from airflow.utils.db_manager import BaseDBManager

PACKAGE_DIR = Path(__file__).parents[1]

_REVISION_HEADS_MAP: dict[str, str] = {
    "0.1.0": "3b9d6e0a47f1",
}


class CalendarManagerDBManager(BaseDBManager):
    """Manages the Calendar Manager provider's tables: ``airflow db migrate`` creates and upgrades them."""

    metadata = calendarmanager_metadata

    version_table_name = "alembic_version_calendarmanager"
    migration_dir = (PACKAGE_DIR / "migrations").as_posix()
    alembic_file = (PACKAGE_DIR / "alembic.ini").as_posix()
    supports_table_dropping = True
    revision_heads_map = _REVISION_HEADS_MAP
