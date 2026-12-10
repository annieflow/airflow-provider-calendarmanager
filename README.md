# airflow-provider-calendarmanager

Calendar timetables for Apache Airflow, and a **Timetable designer** page in the Airflow UI. It gives people a
simpler way to build, manage and reuse timetables, with fewer of the scheduling surprises that come with custom
timetables today.

This is a standalone, third-party package. The same provider is also proposed to Apache Airflow as a community
provider ([apache/airflow#77952](https://github.com/apache/airflow/pull/77952)); this repo is for people who want
to install it today.

## Why

This fills gaps for business use cases that need scheduling outside of cron, like the third business day of the
quarter, the second-to-last day of the month, every other Friday, or every 7 minutes on weekdays except holidays.
Today that means writing a custom timetable.

The Timetable designer page (*Browse > Timetable designer*) lets users create custom timetables without a deep
understanding of Airflow. You pick the days, times and time zone on a calendar, see the next runs before saving,
and use the schedule in a Dag by name:

```python
from airflow.sdk import DAG

from calendarmanager.timetables.named_schedule import NamedScheduleTimetable

with DAG("month_end_close", schedule=NamedScheduleTimetable("month_end_close"), catchup=False):
    ...
```

Edit the schedule in the UI and the Dag picks up the change at its next parse, with nothing to redeploy. The page also
lists every saved timetable and the Dags that use it.

![Editing a schedule: time zone, times, which days, and a calendar of its runs](docs/img/schedule-editor.png)

![The holiday rules and the next date of each](docs/img/holidays.png)

![Every saved timetable, how it runs and the Dags that use it](docs/img/all-timetables.png)

The page is built from Airflow's React plugin template and uses the Airflow UI's own theme, so it follows the UI's
light and dark modes:

![The Timetable designer page in dark mode](docs/img/schedule-editor-dark.png)

## What it handles

- **The scheduler / Dag processor race.** Both processes evaluate timetables, and with custom timetables a run can be
  duplicated or skipped at DST changes. These timetables make sure the scheduler creates exactly one run per slot.
- **Daylight saving time.** A time that doesn't exist when the clocks go forward runs right after the gap, and a time
  that happens twice when they go back runs once. You can also choose to ignore DST and stay on standard time all year.
- **Time zones.** Every schedule has its own IANA time zone.
- **Holidays.** Fixed dates, the n-th weekday of a month, one-time closures, **lunar** holidays (like Easter and the
  Chinese, Korean and Vietnamese calendars) and **solar-term** holidays (like Qingming and Japan's equinox days).

## Install

Requires Airflow 3.4 or later and Python 3.11 or later. Install it in the image or environment that every Airflow
component uses (API server, scheduler, Dag processor, workers):

```bash
pip install "airflow-provider-calendarmanager @ git+https://github.com/annieflow/airflow-provider-calendarmanager@v0.2.0"
```

On a Docker-based deployment, add the same requirement to the image (for example in `requirements.txt`).

Airflow finds it through its provider entry point; there is nothing to copy into the plugins folder. Then run
`airflow db migrate`: the package keeps schedules and holidays in two tables of the metadata database
(`calendarmanager_schedule`, `calendarmanager_holiday`), and Airflow's own migration step creates them. Every change
made on the page is also written to Airflow's audit log (**Browse > Audit Logs**). Do not install it next to the
Apache community version of this provider: both register the same page.

## Timetables in code

```python
import pendulum
from pendulum import Time

from calendarmanager.timetables import BusinessDayTimetable, ValidDayTimetable, WeekDayTimetable

WeekDayTimetable(
    dag_id="x",
    days_of_the_week=[pendulum.FRIDAY],
    times=[Time(17, 0)],
    week_interval=2,
    timezone="Europe/London",
)
ValidDayTimetable(
    dag_id="x", valid_indices=[1, 15], time=Time(6, 0), months=[1, 4, 7, 10], timezone="America/Chicago"
)
BusinessDayTimetable(dag_id="x", business_days_index=[1], from_end=True, hour=18, timezone="America/New_York")
```

## Settings

In the `[calendarmanager]` section of the Airflow configuration (or `AIRFLOW__CALENDARMANAGER__*` environment variables):

| Option | Default | |
|---|---|---|
| `store` | empty | `database` (the package's tables in the metadata database) or `files`; empty picks `files` when `data_dir` is set |
| `data_dir` | empty | a directory every Airflow component mounts, for the `files` store and holidays files |
| `refresh_seconds` | `5` | how often a process re-reads the saved schedules |

## Testing

The tests run on Airflow 3.4.0. Besides unit tests, they cover DST changes and leap years from 2000 to 2100 with a
frozen clock, real Airflow processes, and the race condition between the Dag processor and the scheduler that can
create duplicate runs or skip runs at DST changes. The React page has its own tests.

```bash
AIRFLOW=3.4.0; PYTHON=3.14
pip install "apache-airflow==$AIRFLOW" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-$AIRFLOW/constraints-$PYTHON.txt"
pip install -e ".[test]"
pytest                      # unit tests
pytest tests/integration    # starts real Airflow processes
```

After changing the page (`src/calendarmanager/plugins/www`): `pnpm install && pnpm test && pnpm build`.

## License

Apache License 2.0.
