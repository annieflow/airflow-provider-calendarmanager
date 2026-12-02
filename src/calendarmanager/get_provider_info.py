# SPDX-License-Identifier: Apache-2.0


def get_provider_info():
    return {
        "package-name": "airflow-provider-calendarmanager",
        "name": "Calendar Manager",
        "description": "Calendar timetables for business use cases that need scheduling outside of cron (n-th business day,\ndays counted from the end of a period, every N weeks, a steady pace across hours), with time zones, DST,\nand fixed, lunar and solar-term holidays. The timetables avoid the race between the scheduler and the\nDag processor. A Timetable designer page in the Airflow UI lets users build, preview and manage named\nschedules that Dags use by name.\n",
        "integrations": [
            {
                "integration-name": "Calendar Manager",
                "external-doc-url": "https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/timetable.html",
                "tags": ["software"],
            }
        ],
        "plugins": [
            {
                "name": "timetable_designer",
                "plugin-class": "calendarmanager.plugins.timetable_designer.TimetableDesignerPlugin",
            }
        ],
        "config": {
            "calendarmanager": {
                "description": "Settings of the Calendar Manager timetables and the Timetable designer page.\n",
                "options": {
                    "store": {
                        "description": "Where the Timetable designer saves schedules and holiday rules: ``database`` (two Airflow\nVariables in the metadata database) or ``files`` (JSON files in ``data_dir``). Empty chooses\n``files`` when ``data_dir`` is set and ``database`` otherwise.\n",
                        "version_added": "0.1.0",
                        "type": "string",
                        "example": "database",
                        "default": "",
                    },
                    "data_dir": {
                        "description": "A directory that the API server, scheduler, Dag processor and workers all mount. Used for\nthe ``files`` store and for the holidays files of the timetables. Empty uses the provider's\nbundled data.\n",
                        "version_added": "0.1.0",
                        "type": "string",
                        "example": "/shared/calendarmanager",
                        "default": "",
                    },
                    "refresh_seconds": {
                        "description": "How often, at most, a process re-reads the saved schedules and holiday rules.\n",
                        "version_added": "0.1.0",
                        "type": "float",
                        "example": "5",
                        "default": "5",
                    },
                },
            }
        },
    }
