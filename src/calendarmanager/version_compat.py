# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import functools


@functools.cache
def get_base_airflow_version_tuple() -> tuple[int, int, int]:
    from packaging.version import Version

    from airflow import __version__

    airflow_version = Version(__version__)
    return airflow_version.major, airflow_version.minor, airflow_version.micro


AIRFLOW_V_3_0_PLUS = get_base_airflow_version_tuple() >= (3, 0, 0)

# The Task SDK did not export this from the start of the 3.x line, so it cannot be selected on the
# Airflow version. Where both paths exist they resolve to the same class, which is why falling back to
# the core module is safe. This mirrors how ``common.compat`` maps it.
try:
    from airflow.sdk.exceptions import AirflowNotFoundException
except ImportError:
    from airflow.exceptions import AirflowNotFoundException  # type: ignore[no-redef]

__all__ = [
    "AIRFLOW_V_3_0_PLUS",
    "AirflowNotFoundException",
    "get_base_airflow_version_tuple",
]
