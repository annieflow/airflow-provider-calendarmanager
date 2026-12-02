"""
The real scheduler and the real Dag processor, as separate processes sharing one metadata database, running real Dags
with the clock moved to the instants around daylight-saving changes and leap days (time-machine in each process, see
fakeclock/run_frozen.py). Nothing is mocked: the Dag processor parses the files and writes next-run dates, the
scheduler creates the runs, and both evaluate the timetables on their own, at whatever moment they happen to loop.

The test moves the clock to a few instants around every expected slot (90 s before, 2 s, 60 s and 125 s after: inside and
just outside the 2-minute window in which the scheduler still creates a slot the Dag processor has already passed), then
compares the runs in the database with slots computed with zoneinfo. Each slot must have exactly one run, and no other
run may exist.
"""

import datetime as dt
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import time
import zoneinfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
UTC = dt.timezone.utc
HOLD = float(os.environ.get("TTD_HOLD_SECONDS", "4"))  # real seconds the clock stays at each instant (many loops of each process)

HEAD = """
import pendulum
from pendulum import Time
from airflow.sdk import DAG
from airflow.providers.standard.operators.empty import EmptyOperator
from calendarmanager.timetables import BusinessDayTimetable, ValidDayTimetable, WeekDayTimetable
"""


def dag_file(dag_id, timetable):
    return HEAD + (
        f'with DAG("{dag_id}", schedule={timetable}, start_date=pendulum.datetime(2026, 1, 1, tz="UTC"), catchup=False,'
        f' max_active_runs=1000):\n    EmptyOperator(task_id="t")\n'
    )


def weekday(zone, times):
    ts = ", ".join(f"Time({h}, {m})" for h, m in times)
    return (f'WeekDayTimetable(dag_id="x", days_of_the_week=list(range(7)), times=[{ts}], check_holiday=False, timezone="{zone}")')


def daily_slots(zone, times, first, last):
    """Each local time on each day as an instant. A time inside the gap runs after it; one that happens twice runs once,
    at its second occurrence; two times on one instant run once."""
    tz = zoneinfo.ZoneInfo(zone)
    out, day = set(), first
    while day <= last:
        for h, m in times:
            naive = dt.datetime(day.year, day.month, day.day, h, m)
            later = naive.replace(tzinfo=tz, fold=1).astimezone(UTC)
            earlier = naive.replace(tzinfo=tz, fold=0).astimezone(UTC)
            out.add(max(earlier, later))
        day += dt.timedelta(days=1)
    return out


def utc(*a):
    return dt.datetime(*a, tzinfo=UTC)


D = dt.date
DAY = dt.timedelta(days=1)
# name -> (window start, window end, {dag_id: (timetable source, expected slots)})
SCENARIOS = {
    "us_fall_back_2026": (
        utc(2026, 10, 31, 12), utc(2026, 11, 1, 10),
        {"chicago_daily": (weekday("America/Chicago", [(0, 30), (1, 30), (2, 30)]), daily_slots("America/Chicago", [(0, 30), (1, 30), (2, 30)], D(2026, 10, 30), D(2026, 11, 2)))},
    ),
    "us_spring_forward_2026": (
        utc(2026, 3, 7, 12), utc(2026, 3, 8, 10),
        {"chicago_daily": (weekday("America/Chicago", [(1, 30), (2, 30), (3, 30)]), daily_slots("America/Chicago", [(1, 30), (2, 30), (3, 30)], D(2026, 3, 6), D(2026, 3, 9)))},
    ),
    "sydney_changes_2026": (
        utc(2026, 4, 4, 12), utc(2026, 4, 5, 20),
        {"sydney_daily": (weekday("Australia/Sydney", [(2, 30), (3, 30)]), daily_slots("Australia/Sydney", [(2, 30), (3, 30)], D(2026, 4, 3), D(2026, 4, 6)))},
    ),
    "leap_day_2028": (
        utc(2028, 2, 28, 0), utc(2028, 3, 1, 23),
        {
            "daily_noon_utc": (weekday("UTC", [(12, 0)]), daily_slots("UTC", [(12, 0)], D(2028, 2, 27), D(2028, 3, 2))),
            "feb_last_day": (
                'ValidDayTimetable(dag_id="x", valid_indices=[1], time=Time(18, 0), months=[2], from_end=True, timezone="UTC")',
                {utc(2028, 2, 29, 18)},  # 2028 is a leap year
            ),
        },
    ),
    "not_leap_2100": (
        utc(2100, 2, 27, 0), utc(2100, 3, 2, 23),
        {
            "daily_noon_utc": (weekday("UTC", [(12, 0)]), daily_slots("UTC", [(12, 0)], D(2100, 2, 26), D(2100, 3, 3))),
            "feb_last_day": (
                'ValidDayTimetable(dag_id="x", valid_indices=[1], time=Time(18, 0), months=[2], from_end=True, timezone="UTC")',
                {utc(2100, 2, 28, 18)},  # 2100 is not
            ),
        },
    ),
}


def set_clock(path, t):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(t.isoformat())
    os.replace(tmp, path)


def runs_in(db, dag_id):
    with sqlite3.connect(db, timeout=30) as con:
        rows = con.execute("select run_after from dag_run where dag_id = ?", (dag_id,)).fetchall()
    return sorted(dt.datetime.fromisoformat(r[0]).replace(tzinfo=UTC) for r in rows)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_real_scheduler_and_dag_processor_create_one_run_per_slot(name, tmp_path):
    start, end, dags = SCENARIOS[name]
    root = tmp_path
    (root / "dags").mkdir()
    for dag_id, (timetable, _) in dags.items():
        (root / "dags" / f"{dag_id}.py").write_text(dag_file(dag_id, timetable.replace('dag_id="x"', f'dag_id="{dag_id}"')))
    clock = root / "clock.txt"
    set_clock(clock, start)
    db = root / "home" / "airflow.db"
    base_env = {k: v for k, v in os.environ.items() if not k.startswith(("AIRFLOW__CALENDARMANAGER__", "AIRFLOW__DATABASE__"))}
    base_env.update({
        "AIRFLOW_HOME": str(root / "home"),
        "AIRFLOW__CORE__PLUGINS_FOLDER": tempfile.mkdtemp(prefix="ttd-no-plugins-"),  # the installed provider registers the plugin
        "AIRFLOW__CORE__DAGS_FOLDER": str(root / "dags"),
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CORE__EXECUTOR": "LocalExecutor",
        "AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION": "False",
        "AIRFLOW__API_AUTH__JWT_SECRET": "test-secret-shared-by-all-components",
        "AIRFLOW__SCHEDULER__SCHEDULER_IDLE_SLEEP_TIME": "0.2",
        "AIRFLOW__DAG_PROCESSOR__MIN_FILE_PROCESS_INTERVAL": "1",
        "AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL": "1",
        "PYTHONPATH": str(ROOT),
    })  # fmt: skip
    cmd = [sys.executable, "-m", "airflow"]
    subprocess.run([*cmd, "db", "migrate"], env=base_env, check=True, capture_output=True)
    env = {**base_env, "TTD_FAKE_CLOCK_FILE": str(clock)}
    frozen = [sys.executable, str(ROOT / "tests" / "integration" / "fakeclock" / "run_frozen.py")]
    procs, logs = [], []
    for proc_name in ("dag-processor", "scheduler"):
        log = root / f"{proc_name}.log"
        logs.append(log)
        procs.append(subprocess.Popen([*frozen, proc_name], env=env, stdout=open(log, "w"), stderr=subprocess.STDOUT))
    try:
        # both processes parse and schedule at the window's start before the clock moves
        deadline = time.time() + 180
        while time.time() < deadline and not all(runs_ready(db, d) for d in dags):
            time.sleep(1)
        assert all(runs_ready(db, d) for d in dags), "the Dag processor never wrote the Dags\n" + tail(logs)
        slots = sorted(set().union(*(s for _, s in dags.values())))
        instants = []
        for s in slots:
            if start < s <= end:
                instants += [s - dt.timedelta(seconds=90), s + dt.timedelta(seconds=2), s + dt.timedelta(seconds=60), s + dt.timedelta(seconds=125)]
        instants.append(end)
        for t in sorted(i for i in set(instants) if start <= i <= end):
            set_clock(clock, t)
            time.sleep(HOLD)
        time.sleep(HOLD)
        for p in procs:
            assert p.poll() is None, "a scheduler or Dag-processor process died\n" + tail(logs)
        for dag_id, (_, expected) in dags.items():
            wanted = sorted(s for s in expected if start < s <= end)
            got = runs_in(db, dag_id)
            assert got == wanted, f"{name}/{dag_id}: runs {[g.isoformat() for g in got]} != slots {[w.isoformat() for w in wanted]}\n" + tail(logs)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()


def runs_ready(db, dag_id):
    try:
        with sqlite3.connect(db, timeout=30) as con:
            return con.execute("select count(*) from dag where dag_id = ? and next_dagrun_create_after is not null", (dag_id,)).fetchone()[0] == 1
    except sqlite3.Error:
        return False


def tail(logs):
    return "\n".join(f"--- {p.name}\n{p.read_text()[-2500:]}" for p in logs)
