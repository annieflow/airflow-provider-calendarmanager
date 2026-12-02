"""
The Timetable designer page against a real Airflow API server, with real users (an admin and a viewer): who may read,
who may change, that the page's script and the plugin registration are served, and that a Dag using a schedule saved
through the API goes through Airflow's own Dag parsing and storage.

Starts `airflow api-server` on a free port with a throwaway Airflow home and a copy of the data directory.
"""

import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PREFIX = "/timetable-designer"
XMAS = {"name": "Christmas", "rule": {"type": "fixed", "month": 12, "day": 25}}
BODY = {"name": "live_test", "timezone": "UTC", "times": ["10:00"], "rule": {"type": "weekly", "days": [0]}}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def request(base, path, method="GET", token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    root = tmp_path_factory.mktemp("live")
    data = root / "data"
    data.mkdir()  # an empty data directory: nothing saved, no holidays
    (root / "dags").mkdir()
    (root / "pw.json").write_text(json.dumps({"admin": "adminpw", "viewer": "viewerpw"}))
    env = {
        **os.environ,
        "AIRFLOW_HOME": str(root / "home"),
        "AIRFLOW__CORE__PLUGINS_FOLDER": tempfile.mkdtemp(prefix="ttd-no-plugins-"),  # the installed provider registers the plugin
        "AIRFLOW__CORE__DAGS_FOLDER": str(root / "dags"),
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS": "False",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS": "admin:ADMIN,viewer:VIEWER",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE": str(root / "pw.json"),
        "AIRFLOW__CALENDARMANAGER__DATA_DIR": str(data),
        "PYTHONPATH": str(ROOT),
    }
    airflow = [sys.executable, "-m", "airflow"]
    subprocess.run([*airflow, "db", "migrate"], env=env, check=True, capture_output=True)
    port = free_port()
    log = open(root / "api.log", "w")
    server = subprocess.Popen([*airflow, "api-server", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            try:
                if request(base, f"{PREFIX}/static/main.js")[0] == 200:
                    break
            except (urllib.error.URLError, ConnectionError, OSError):
                time.sleep(1)
        else:
            pytest.fail("the API server did not start:\n" + (root / "api.log").read_text()[-2000:])

        def token(user, password):
            status, body = request(base, "/auth/token", "POST", body={"username": user, "password": password})
            assert status in (200, 201), body
            return body["access_token"]

        yield {"base": base, "admin": token("admin", "adminpw"), "viewer": token("viewer", "viewerpw"), "root": root, "env": env, "data": data}
    finally:
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
        log.close()


def test_the_scripts_are_public_and_the_data_needs_a_login(live):
    base = live["base"]
    status, body = request(base, f"{PREFIX}/static/main.js")
    assert status == 200 and b"AirflowPlugin" in body
    for path in ("/api/info", "/api/schedules", "/api/holidays"):
        assert request(base, PREFIX + path)[0] == 401
    assert request(base, f"{PREFIX}/api/schedules/live_test", "PUT", body=BODY)[0] == 401


def test_a_viewer_can_read_and_preview_but_not_change_anything(live):
    base, token = live["base"], live["viewer"]
    status, info = request(base, f"{PREFIX}/api/info", token=token)
    assert status == 200 and info["user"] == "viewer" and info["can_edit"] is False
    assert request(base, f"{PREFIX}/api/schedules", token=token)[0] == 200
    preview = {"definition": BODY, "start": "2026-12-01", "end": "2026-12-31"}
    status, result = request(base, f"{PREFIX}/api/preview", "POST", token, preview)
    assert status == 200 and result["run_days"][0] == "2026-12-07"
    assert request(base, f"{PREFIX}/api/schedules/live_test", "PUT", token, BODY)[0] == 403
    assert request(base, f"{PREFIX}/api/schedules/live_test", "DELETE", token)[0] == 403
    assert request(base, f"{PREFIX}/api/holidays", "PUT", token, {"holidays": [XMAS]})[0] == 403
    assert not (live["data"] / "custom_schedules.json").exists()  # nothing was written


def test_an_admin_can_save_read_and_delete_and_the_files_are_written(live):
    base, token = live["base"], live["admin"]
    status, info = request(base, f"{PREFIX}/api/info", token=token)
    assert status == 200 and info["can_edit"] is True
    assert info["storage"] == "files" and info["shared_storage"] is True and info["stored_in"] == str(live["data"])
    status, saved = request(base, f"{PREFIX}/api/schedules/live_test", "PUT", token, BODY)
    assert status == 200 and saved["updated_by"] == "admin"
    stored = json.loads((live["data"] / "custom_schedules.json").read_text())
    assert stored["schedules"]["live_test"]["rule"] == {"days": [0], "type": "weekly", "week_interval": 1, "week_offset": 0}
    saved = request(base, f"{PREFIX}/api/holidays", "PUT", token, {"holidays": [XMAS]})[1]["holidays"]
    assert [(h["name"], h["kind"], h["how"]) for h in saved] == [("Christmas", "Fixed date", "Fixed date: December 25 every year")]
    assert request(base, f"{PREFIX}/api/holidays", "PUT", token, {"holidays": []})[1] == {"holidays": []}
    status, zones = request(base, f"{PREFIX}/api/zones", token=token)
    assert status == 200 and any(z["name"] == "Europe/Berlin" and z["observes_dst"] for z in zones["zones"])
    assert request(base, f"{PREFIX}/api/schedules/live_test", "PUT", token, {**BODY, "times": ["8am"]})[0] == 422
    assert request(base, f"{PREFIX}/api/schedules/live_test", "DELETE", token)[0] == 200
    assert request(base, f"{PREFIX}/api/schedules/live_test", token=token)[0] == 404


def test_airflow_lists_the_plugin_with_its_page_its_api_and_its_timetables(live):
    import airflow

    status, body = request(live["base"], "/api/v2/plugins", token=live["admin"])
    assert status == 200
    plugin = next(p for p in body["plugins"] if p["name"] == "Timetable designer")
    assert len(plugin["timetables"]) == 4
    assert [a["url_prefix"] for a in plugin["fastapi_apps"]] == [PREFIX]
    if tuple(int(x) for x in airflow.__version__.split(".")[:2]) >= (3, 1):  # React apps arrived in Airflow 3.1
        assert [(a["url_route"], a["bundle_url"]) for a in plugin["react_apps"]] == [
            ("timetable-designer", f"{PREFIX}/static/main.js")
        ]


def test_a_dag_using_a_schedule_saved_through_the_api_is_parsed_stored_and_scheduled_by_airflow(live):
    base, token, root, env = live["base"], live["admin"], live["root"], live["env"]
    picked = {**BODY, "name": "picked_days", "timezone": "America/Chicago", "rule": {"type": "dates", "dates": ["2099-01-04", "2099-01-05"]}}
    assert request(base, f"{PREFIX}/api/schedules/picked_days", "PUT", token, picked)[0] == 200
    (root / "dags" / "picked_days_dag.py").write_text(
        "import pendulum\n"
        "from airflow.providers.standard.operators.empty import EmptyOperator\n"
        "from airflow.sdk import DAG\n"
        "from calendarmanager.timetables.named_schedule import NamedScheduleTimetable\n"
        'with DAG("picked_days", schedule=NamedScheduleTimetable("picked_days"), '
        'start_date=pendulum.datetime(2026, 1, 1, tz="America/Chicago"), catchup=False):\n'
        '    EmptyOperator(task_id="t")\n'
    )
    airflow = [sys.executable, "-m", "airflow"]
    run = lambda *args: subprocess.run([*airflow, *args], env=env, capture_output=True, text=True)  # noqa: E731
    reserialized = run("dags", "reserialize")
    assert reserialized.returncode == 0, reserialized.stderr[-1500:]
    out = run("dags", "next-execution", "picked_days", "--num-executions", "3").stdout
    lines = [line for line in out.splitlines() if line[:4] == "2026" or line[:4] == "2099"]
    assert any(line.startswith("2099-01-04T16:00:00") for line in lines), out[-1500:]  # 10:00 Central: the 2nd interval starts there
    assert out.rstrip().endswith("None")  # and nothing after the second picked day
    status, dags = request(base, "/api/v2/dags?dag_id_pattern=picked_days", token=token)
    assert status == 200 and dags["dags"][0]["timetable_summary"].startswith("picked_days: 2 picked days, 2099-01-04 to 2099-01-05")
