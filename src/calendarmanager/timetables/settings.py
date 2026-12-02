# SPDX-License-Identifier: Apache-2.0
"""
Settings of the Calendar Manager provider.

The provider's settings, in the ``[calendarmanager]`` section of the Airflow configuration (or the matching
``AIRFLOW__CALENDARMANAGER__<OPTION>`` environment variables). Read on every call, so a change applies without
re-importing anything.
"""

from __future__ import annotations

SECTION = "calendarmanager"


def get(option: str, fallback: str = "") -> str:
    from airflow.providers.common.compat.sdk import conf

    return (conf.get(SECTION, option, fallback=fallback) or "").strip()


def data_dir() -> str:
    """``[calendarmanager] data_dir``: a directory every Airflow component mounts, or empty."""
    return get("data_dir")


def store() -> str:
    """``[calendarmanager] store``: ``database``, ``files``, or empty to choose from ``data_dir``."""
    return get("store").lower()


def refresh_seconds() -> str:
    """``[calendarmanager] refresh_seconds``: how often a process re-reads the saved schedules."""
    return get("refresh_seconds", "5")
