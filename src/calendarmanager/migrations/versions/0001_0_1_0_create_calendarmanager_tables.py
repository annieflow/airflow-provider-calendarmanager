# SPDX-License-Identifier: Apache-2.0

"""
Create the Calendar Manager tables.

Revision ID: 7c1e5a93b2d4
Revises:
Create Date: 2026-12-04 00:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import MEDIUMTEXT

# revision identifiers, used by Alembic.
revision = "7c1e5a93b2d4"
down_revision = None
branch_labels = None
depends_on = None
calendarmanager_version = "0.1.0"


def upgrade() -> None:
    op.create_table(
        "calendarmanager_schedule",
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("observe_dst", sa.Boolean(), nullable=False),
        sa.Column("skip_holidays", sa.Boolean(), nullable=False),
        sa.Column("times", sa.Text(), nullable=False),
        sa.Column("business_hours", sa.Text(), nullable=True),
        sa.Column("rule", sa.Text().with_variant(MEDIUMTEXT(), "mysql"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(length=500), nullable=False),
        sa.PrimaryKeyConstraint("name", name=op.f("calendarmanager_schedule_pkey")),
    )
    op.create_table(
        "calendarmanager_holiday",
        sa.Column("position", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("rule", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("position", name=op.f("calendarmanager_holiday_pkey")),
    )


def downgrade() -> None:
    op.drop_table("calendarmanager_holiday")
    op.drop_table("calendarmanager_schedule")
