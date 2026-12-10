# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import packaging.version

from airflow import __version__ as airflow_version

__all__ = ["__version__"]

__version__ = "0.2.0"

if packaging.version.parse(packaging.version.parse(airflow_version).base_version) < packaging.version.parse(
    "3.4.0"
):
    raise RuntimeError(
        f"The package `airflow-provider-calendarmanager:{__version__}` needs Apache Airflow 3.4.0+"
    )
