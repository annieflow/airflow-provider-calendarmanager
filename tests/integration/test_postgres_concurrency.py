"""
Concurrent saves from several processes against PostgreSQL (what production Airflow uses): the row lock makes every
read-modify-write of the schedule rows wait for the previous one, and a save that inserts a row another writer inserted
first is retried. Nothing is lost.

Needs a PostgreSQL database it may migrate and write to:
    TIMETABLE_DESIGNER_TEST_POSTGRES=postgresql+psycopg2://postgres:pw@127.0.0.1:55432/airflow pytest dev/integration_tests/test_postgres_concurrency.py
"""

import json
import os
import pathlib
import subprocess
import sys
import textwrap
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
URL = os.environ.get("TIMETABLE_DESIGNER_TEST_POSTGRES")
WRITERS, EACH = 8, 6

pytestmark = pytest.mark.skipif(not URL, reason="set TIMETABLE_DESIGNER_TEST_POSTGRES to a PostgreSQL URL to run")

WRITER = textwrap.dedent("""
    import sys, time
    from calendarmanager.timetables import store
    writer, each, start_at = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
    while time.time() < start_at:
        time.sleep(0.005)
    for i in range(each):
        store.save_schedule({"name": f"w{writer}_{i}", "timezone": "UTC", "times": ["08:00"], "rule": {"type": "weekly", "days": [writer % 7]}}, user=f"writer{writer}")
    store.delete_schedule(f"w{writer}_0")
    print("done")
""")


def test_concurrent_writers_in_separate_processes_lose_nothing(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("AIRFLOW__CALENDARMANAGER__")}
    env.update({
        "AIRFLOW_HOME": str(tmp_path / "home"),
        "AIRFLOW__DATABASE__SQL_ALCHEMY_CONN": URL,
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CALENDARMANAGER__STORE": "database",
        "AIRFLOW__CALENDARMANAGER__REFRESH_SECONDS": "0",
    })  # fmt: skip
    run = lambda *args: subprocess.run([sys.executable, *args], env=env, capture_output=True, text=True)  # noqa: E731
    migrated = run("-m", "airflow", "db", "migrate")
    assert migrated.returncode == 0, migrated.stderr[-2000:]
    reset = run(
        "-c",
        "from sqlalchemy import delete\n"
        "from calendarmanager.models.tables import ScheduleModel\n"
        "from airflow.utils.session import create_session\n"
        "with create_session() as session:\n    session.execute(delete(ScheduleModel))",
    )
    assert reset.returncode == 0, reset.stderr[-1500:]
    script = tmp_path / "writer.py"
    script.write_text(WRITER)
    start_at = str(time.time() + 8)  # all writers start together, after their imports
    procs = [
        subprocess.Popen([sys.executable, str(script), str(w), str(EACH), start_at], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for w in range(WRITERS)
    ]  # fmt: skip
    outputs = [p.communicate(timeout=180) for p in procs]
    assert all(p.returncode == 0 for p in procs), [err[-1500:] for _, err in outputs if err]
    check = run("-c", "import json; from calendarmanager.timetables import store; print(json.dumps([s['name'] for s in store.list_schedules()]))")
    assert check.returncode == 0, check.stderr[-1500:]
    names = json.loads(check.stdout.strip().splitlines()[-1])
    expected = sorted(f"w{w}_{i}" for w in range(WRITERS) for i in range(1, EACH))  # each writer deleted its first
    assert sorted(names) == expected
