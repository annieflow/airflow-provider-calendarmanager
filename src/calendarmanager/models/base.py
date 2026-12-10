# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import registry

from airflow.models.base import _get_schema, naming_convention

# The provider's tables are kept apart from Airflow core's metadata, so they are created and migrated only through
# this provider's database manager (``airflow db migrate``).
calendarmanager_metadata = MetaData(schema=_get_schema(), naming_convention=naming_convention)
_registry = registry(metadata=calendarmanager_metadata)
Base = _registry.generate_base()
Base.__allow_unmapped__ = True
