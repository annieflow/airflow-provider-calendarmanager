# SPDX-License-Identifier: Apache-2.0

"""
Give each schedule its own holidays.

Adds ``calendarmanager_schedule.holidays`` (a JSON list of holiday rules; NULL means the schedule has none of its own and
uses the shared list). Every schedule that already skips holidays gets a copy of the shared list as its own, so what it
skips does not change; schedules that do not skip holidays get an empty list.

Revision ID: 3b9d6e0a47f1
Revises: 7c1e5a93b2d4
Create Date: 2026-12-10 00:00:00.000000
"""

from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "3b9d6e0a47f1"
down_revision = "7c1e5a93b2d4"
branch_labels = None
depends_on = None
calendarmanager_version = "0.1.0"


def _dump(value) -> str:
    return json.dumps(value, separators=(",", ":"), sort_keys=True)  # the form the store writes


def upgrade() -> None:
    op.add_column("calendarmanager_schedule", sa.Column("holidays", sa.Text(), nullable=True))
    bind = op.get_bind()
    shared = [
        {"name": name, "rule": json.loads(rule)}
        for name, rule in bind.execute(
            sa.text("SELECT name, rule FROM calendarmanager_holiday ORDER BY position")
        )
    ]
    schedule = sa.table(
        "calendarmanager_schedule",
        sa.column("skip_holidays", sa.Boolean),
        sa.column("holidays", sa.Text),
    )
    op.execute(schedule.update().where(schedule.c.skip_holidays.is_(True)).values(holidays=_dump(shared)))
    op.execute(schedule.update().where(schedule.c.skip_holidays.is_(False)).values(holidays=_dump([])))


def downgrade() -> None:
    op.drop_column("calendarmanager_schedule", "holidays")
