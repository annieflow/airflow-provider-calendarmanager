"""
The database storage end to end, in a real Airflow: API server, Dag processor, scheduler and a LocalExecutor worker,
as separate processes sharing only the metadata database (no data directory at all).

* a schedule saved through the page's API (it goes to the provider's tables) is described in the Dag list: the Dag
  file is parsed with direct database access blocked, so it reads nothing, and the Dag processor's main process
  looks the schedule up;
* an edit made afterwards reaches the Dag without a restart or a deploy;
* a task on the worker, where direct database access is blocked too, loads the Dag file and cannot read the tables;
* a Dag that names a schedule that was never saved still loads.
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
DAG_ID = "db_stored_schedule"
SCHEDULE = {"name": "db_daily", "timezone": "America/Chicago", "times": ["06:00"], "rule": {"type": "weekly", "days": [0, 1, 2, 3, 4, 5, 6]}}
SPARE = {**SCHEDULE, "name": "db_spare", "times": ["23:00"]}
_HEAD = "import pendulum\nfrom airflow.sdk import DAG\nfrom airflow.providers.standard.operators.empty import EmptyOperator\n"
_START = 'start_date=pendulum.datetime(2026, 1, 1, tz="UTC"), catchup=False'
OTHER_DAGS = {  # a second Dag on a saved timetable, one on a timetable defined in code, one on cron
    "spare_user.py": _HEAD + "from calendarmanager.timetables.named_schedule import NamedScheduleTimetable\n"
    f'with DAG("spare_user", schedule=NamedScheduleTimetable("db_spare"), {_START}):\n    EmptyOperator(task_id="t")\n',
    "code_timetable.py": _HEAD + "from pendulum import Time\nfrom calendarmanager.timetables.weekday import WeekDayTimetable\n"
    f'with DAG("code_timetable", schedule=WeekDayTimetable(dag_id="code_timetable", days_of_the_week=[0], times=[Time(8)]), {_START}):\n'
    '    EmptyOperator(task_id="t")\n',
    "cron_only.py": _HEAD + f'with DAG("cron_only", schedule="0 8 * * *", {_START}):\n    EmptyOperator(task_id="t")\n',
}
DAG_FILE = f'''
import pendulum
from airflow.sdk import DAG, task
from calendarmanager.timetables.named_schedule import NamedScheduleTimetable

with DAG("{DAG_ID}", schedule=NamedScheduleTimetable("db_daily"), start_date=pendulum.datetime(2026, 1, 1, tz="UTC"), catchup=False):

    @task
    def read_the_schedule_on_the_worker():
        from calendarmanager.timetables import store
        assert not store.orm_allowed(), "expected Airflow to block direct database access in a task"
        return store.can_read()

    read_the_schedule_on_the_worker()
'''


POSTGRES = os.environ.get("TIMETABLE_DESIGNER_TEST_POSTGRES")  # set: run on this database, which is dropped and recreated


def reset_postgres(url: str) -> None:
    """Drop and recreate the database `url` names (never the maintenance database `postgres`)."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    target = make_url(url)
    assert target.database not in (None, "postgres", "template1"), "give a scratch database, it is emptied"
    engine = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with engine.connect() as con:
        con.execute(text("select pg_terminate_backend(pid) from pg_stat_activity where datname = :n and pid <> pg_backend_pid()"), {"n": target.database})
        con.execute(text(f'drop database if exists "{target.database}"'))
        con.execute(text(f'create database "{target.database}"'))
    engine.dispose()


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


def wait_for(what, check, logs, timeout=240):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = check()
            if last:
                return last
        except (urllib.error.URLError, ConnectionError, OSError):
            pass
        time.sleep(2)
    tails = "\n".join(f"--- {p.name}\n{p.read_text()[-2500:]}" for p in logs)
    pytest.fail(f"timed out waiting for {what} (last: {last!r})\n{tails}")


@pytest.fixture(scope="module")
def airflow(tmp_path_factory):
    root = tmp_path_factory.mktemp("dbstore")
    (root / "dags").mkdir()
    (root / "pw.json").write_text(json.dumps({"admin": "adminpw"}))
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("AIRFLOW__CALENDARMANAGER__", "AIRFLOW__DATABASE__"))
    }  # nothing chooses files: the default storage is the database
    env.update({
        "AIRFLOW_HOME": str(root / "home"),
        "AIRFLOW__CORE__PLUGINS_FOLDER": tempfile.mkdtemp(prefix="ttd-no-plugins-"),  # the installed provider registers the plugin
        "AIRFLOW__CORE__DAGS_FOLDER": str(root / "dags"),
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CORE__EXECUTOR": "LocalExecutor",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS": "False",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS": "admin:ADMIN",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE": str(root / "pw.json"),
        "AIRFLOW__CORE__EXECUTION_API_SERVER_URL": f"{base}/execution/",
        "AIRFLOW__API__BASE_URL": base,
        "AIRFLOW__API_AUTH__JWT_SECRET": "test-secret-shared-by-all-components",
        "AIRFLOW__DAG_PROCESSOR__MIN_FILE_PROCESS_INTERVAL": "5",
        "AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL": "5",
        "AIRFLOW__CALENDARMANAGER__REFRESH_SECONDS": "1",
        "PYTHONPATH": str(ROOT),
    })  # fmt: skip
    if POSTGRES:  # the same processes on PostgreSQL (what production uses): an emptied database, not SQLite
        env["AIRFLOW__DATABASE__SQL_ALCHEMY_CONN"] = POSTGRES
        reset_postgres(POSTGRES)
    airflow_cmd = [sys.executable, "-m", "airflow"]
    subprocess.run([*airflow_cmd, "db", "migrate"], env=env, check=True, capture_output=True)
    procs, logs = [], []

    def start(name, *args):
        log = root / f"{name}.log"
        logs.append(log)
        procs.append(subprocess.Popen([*airflow_cmd, *args], env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT))

    start("api-server", "api-server", "--port", str(port))
    try:
        wait_for("the API server", lambda: request(base, f"{PREFIX}/static/main.js")[0] == 200, logs, 120)
        status, body = request(base, "/auth/token", "POST", body={"username": "admin", "password": "adminpw"})
        assert status in (200, 201), body
        token = body["access_token"]
        assert request(base, f"{PREFIX}/api/schedules/db_daily", "PUT", token, SCHEDULE)[0] == 200
        assert request(base, f"{PREFIX}/api/schedules/db_spare", "PUT", token, SPARE)[0] == 200
        (root / "dags" / "db_stored_schedule.py").write_text(DAG_FILE)
        for file_name, source in OTHER_DAGS.items():
            (root / "dags" / file_name).write_text(source)
        start("dag-processor", "dag-processor")
        start("scheduler", "scheduler")
        yield {"base": base, "token": token, "root": root, "logs": logs, "env": env}
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()


def dag(airflow):
    status, body = request(airflow["base"], f"/api/v2/dags/{DAG_ID}", token=airflow["token"])
    return body if status == 200 else None


def test_the_page_reports_database_storage(airflow):
    status, info = request(airflow["base"], f"{PREFIX}/api/info", token=airflow["token"])
    assert status == 200 and info["storage"] == "database" and info["shared_storage"] is True


def test_the_dag_processor_parses_the_dag_with_the_schedule_from_the_database(airflow):
    found = wait_for("the Dag to be parsed", lambda: dag(airflow), airflow["logs"])
    status, errors = request(airflow["base"], "/api/v2/importErrors", token=airflow["token"])
    assert status == 200 and errors["import_errors"] == [], errors
    assert found["timetable_summary"] == "db_daily: every Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday at 06:00 America/Chicago (daylight saving time observed)"
    assert not (airflow["root"] / "home" / "custom_schedules.json").exists()


def test_an_edit_on_the_page_reaches_the_parsed_dag_without_a_restart(airflow):
    wait_for("the Dag to be parsed", lambda: dag(airflow), airflow["logs"])
    edited = {**SCHEDULE, "times": ["07:30"]}
    assert request(airflow["base"], f"{PREFIX}/api/schedules/db_daily", "PUT", airflow["token"], edited)[0] == 200
    wait_for("the edit to reach the Dag", lambda: "at 07:30 America/Chicago" in (dag(airflow) or {}).get("timetable_summary", ""), airflow["logs"], 120)


def test_a_task_on_the_worker_loads_the_dag_and_cannot_read_the_tables(airflow):
    base, token = airflow["base"], airflow["token"]
    wait_for("the Dag to be parsed", lambda: dag(airflow), airflow["logs"])
    assert request(base, f"/api/v2/dags/{DAG_ID}", "PATCH", token, {"is_paused": False})[0] == 200
    status, run = request(base, f"/api/v2/dags/{DAG_ID}/dagRuns", "POST", token, {"logical_date": None})
    assert status in (200, 201), run
    run_id = run["dag_run_id"]

    def finished():
        state = request(base, f"/api/v2/dags/{DAG_ID}/dagRuns/{run_id}", token=token)[1]["state"]
        return state if state in ("success", "failed") else None

    assert wait_for("the Dag run to finish", finished, airflow["logs"]) == "success"
    path = f"/api/v2/dags/{DAG_ID}/dagRuns/{run_id}/taskInstances/read_the_schedule_on_the_worker/xcomEntries/return_value"
    status, xcom = request(base, path, token=token)
    assert status == 200 and xcom["value"] in (False, "false", "False"), xcom


def test_all_timetables_lists_each_saved_timetable_with_the_dags_that_use_it(airflow):
    import airflow as airflow_pkg

    base, token = airflow["base"], airflow["token"]

    def listed():
        body = request(base, f"{PREFIX}/api/timetables", token=token)[1]
        uses = {t["name"]: [d["dag_id"] for d in t["dags"]] for t in body["timetables"]}
        return body if uses.get("db_daily") == [DAG_ID] and uses.get("db_spare") == ["spare_user"] else None

    body = wait_for("the timetables tab to list both Dags", listed, airflow["logs"], 180)
    assert body["missing"] == [] and body["usage_error"] is None
    assert "cron_only" not in json.dumps(body)  # a cron Dag uses no timetable of this plugin
    if tuple(int(x) for x in airflow_pkg.__version__.split(".")[:2]) >= (3, 2):  # 3.2 records each Dag's timetable class
        assert [(d["dag_id"], d["timetable"]) for d in body["code"]] == [("code_timetable", "WeekDayTimetable")]
        assert body["code_listed"] is True
    else:
        assert body["code_listed"] is False


def test_deleting_a_timetable_in_use_leaves_its_dag_loading_and_listed_as_not_saved(airflow):
    base, token = airflow["base"], airflow["token"]
    assert request(base, f"{PREFIX}/api/schedules/delete", "POST", token, {"names": ["db_spare"]})[1] == {"deleted": ["db_spare"]}

    def orphaned():
        body = request(base, f"{PREFIX}/api/timetables", token=token)[1]
        return body if [m["name"] for m in body["missing"]] == ["db_spare"] else None

    body = wait_for("the Dag to be listed as naming a deleted timetable", orphaned, airflow["logs"], 180)
    assert [d["dag_id"] for d in body["missing"][0]["dags"]] == ["spare_user"]
    assert "db_spare" not in [t["name"] for t in body["timetables"]]
    assert request(base, "/api/v2/importErrors", token=token)[1]["import_errors"] == []  # the Dag still loads
