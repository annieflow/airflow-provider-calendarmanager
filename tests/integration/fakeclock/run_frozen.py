"""
Run an `airflow` command (scheduler, dag-processor) with its clock frozen at the UTC time written in the file named by
TTD_FAKE_CLOCK_FILE, and following that file whenever the test rewrites it:

    python run_frozen.py scheduler

The clock is time-machine's, not freezegun's: freezegun crashes these processes (a segmentation fault in the garbage
collector shortly after it starts, Python 3.12 on macOS), and under freezegun pendulum 3.3 converts instants in a repeated
DST hour to the wrong offset (see tests/plugins/timetable_designer/test_live_scheduler_frozen_clock.py). time-machine leaves
`time.monotonic` alone, which Airflow's timeouts and loop timers need (a clock that jumps by hours would make every parse
look timed out).

Airflow is imported first and the clock started after, so settings are initialised on the real clock. Processes the command
forks share the frozen clock; the Dag processor's parsing processes do not need it (the next-run dates are computed in
the Dag processor itself, not while a file is parsed).

SQL `now()`, which the scheduler's "which Dags are due" query uses, is the database's own clock and cannot be frozen
from Python. On SQLite it is replaced here by a function that returns the same frozen time.
"""

import datetime as dt
import os
import sys
import threading
import time

import airflow  # noqa: F401  (settings are initialised before the clock moves)
import pendulum  # noqa: F401
import time_machine
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql import functions



def run():
    _PATH = os.environ["TTD_FAKE_CLOCK_FILE"]
    _real_sleep = time.sleep


    def _read():
        with open(_PATH) as f:
            return dt.datetime.fromisoformat(f.read().strip()).astimezone(dt.timezone.utc)


    _now = [_read()]
    _clock = time_machine.travel(_now[0], tick=False).start()  # the started clock is the object with move_to


    def _follow():
        last = None
        while True:
            try:
                t = _read()
                if t != last:
                    _now[0] = last = t
                    _clock.move_to(t)
            except (OSError, ValueError):
                pass
            _real_sleep(0.05)


    threading.Thread(target=_follow, daemon=True, name="fake-clock").start()


    @compiles(functions.now, "sqlite")
    def _sqlite_now(element, compiler, **kw):
        return "fake_now()"


    @event.listens_for(Engine, "connect")
    def _install(dbapi_connection, _record):
        try:
            dbapi_connection.create_function("fake_now", 0, lambda: _now[0].strftime("%Y-%m-%d %H:%M:%S.%f"))
        except AttributeError:  # not SQLite
            pass


    from airflow.__main__ import main

    sys.argv = ["airflow", *sys.argv[1:]]
    main()


if __name__ == "__main__":  # multiprocessing's spawn start method (macOS) imports this file again in each child
    run()
