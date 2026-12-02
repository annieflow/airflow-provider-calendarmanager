# SPDX-License-Identifier: Apache-2.0
"""
The Timetable designer page: its React app and FastAPI app.

The Timetable designer page of the Airflow UI: a React app (../www, built into www/dist/main.js) and the FastAPI app
behind it. FASTAPI_APPS and REACT_APPS are the AirflowPlugin attributes that register them.

Paths work wherever the API server is reachable, not just on localhost:
* Airflow mounts the FastAPI app at URL_PREFIX under its own root path, the path of `[api] base_url`
  (e.g. https://airflow.example.com/airflow/), on every API server replica.
* The UI loads the page's script with `import(bundle_url)` exactly as registered, so the bundle URL includes that root
  path. It is a path, never a host, so it works behind any load balancer or proxy that serves Airflow.
* The page calls its API relative to the document's <base href>, which Airflow sets to the same root path.
"""

from urllib.parse import urlsplit

from calendarmanager.plugins.designer.api import URL_PREFIX, create_app


def api_root_path() -> str:
    """Return the path the API server is served under (`[api] base_url`): "" at the root, else e.g. "/airflow"."""
    try:
        from airflow.providers.common.compat.sdk import conf

        base_url = conf.get("api", "base_url", fallback="") or ""
    except Exception:  # pragma: no cover - configuration unavailable
        base_url = ""
    return urlsplit(base_url).path.rstrip("/")


def bundle_url() -> str:
    return f"{api_root_path()}{URL_PREFIX}/static/main.js"


FASTAPI_APPS = [{"app": create_app(), "url_prefix": URL_PREFIX, "name": "Timetable designer"}]
REACT_APPS = [
    {
        "name": "Timetable designer",
        "bundle_url": bundle_url(),
        "url_route": "timetable-designer",
        "destination": "nav",
        "category": "browse",
    }
]
