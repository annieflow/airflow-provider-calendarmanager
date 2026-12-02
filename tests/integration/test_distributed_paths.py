"""
The plugin as a remote, distributed deployment uses it, not only on localhost:

* installed as a package (the provider's wheel) and registered by its entry points, with an empty plugins folder:
  what an image that pip-installs the provider gives every component;
* the API server served under a sub-path (`[api] base_url`, as behind a proxy): the page's script, its API
  and the registration all carry that path, and nothing is served at the bare root.
"""

import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROVIDER = ROOT
PACKAGE = "calendarmanager"
SUB = "/airflow"
PREFIX = f"{SUB}/timetable-designer"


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


@pytest.mark.parametrize(
    "base_url,expected",
    [
        ("", "/timetable-designer/static/main.js"),
        ("http://localhost:8080", "/timetable-designer/static/main.js"),
        ("https://airflow.example.com/airflow/", "/airflow/timetable-designer/static/main.js"),
        ("https://org.example.run/d1abc2", "/d1abc2/timetable-designer/static/main.js"),
    ],
)
def test_the_bundle_url_carries_the_api_servers_path_never_a_host(base_url, expected):
    env = {**os.environ, "AIRFLOW__API__BASE_URL": base_url}
    code = "from calendarmanager.plugins.designer import REACT_APPS; print(REACT_APPS[0]['bundle_url'])"
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.stdout.strip().splitlines()[-1] == expected, result.stderr[-1500:]


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    """The provider's wheel, installed into a directory of its own (no plugins folder involved)."""
    pytest.importorskip("hatchling")
    root = tmp_path_factory.mktemp("pkg")
    source = root / "src"
    shutil.copytree(PROVIDER, source, ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".pytest_cache", "build", "*.egg-info"))
    wheel = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation", "-w", str(root / "dist"), str(source)],
        capture_output=True, text=True,
    )  # fmt: skip
    assert wheel.returncode == 0, wheel.stdout[-1500:] + wheel.stderr[-1500:]
    built = next((root / "dist").glob("airflow_provider_calendarmanager-*.whl"))
    site = root / "site"
    done = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(site), str(built)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    return {"site": site, "wheel": built}


def test_the_wheel_contains_the_page_and_the_entry_point(installed):
    import zipfile

    names = zipfile.ZipFile(installed["wheel"]).namelist()
    assert f"{PACKAGE}/plugins/www/dist/main.js" in names and f"{PACKAGE}/data/holidays.json" in names
    assert f"{PACKAGE}/timetables/named_schedule.py" in names and f"{PACKAGE}/get_provider_info.py" in names
    assert not any("node_modules" in n for n in names)  # like edge3, the React source ships; its dependencies do not
    entry_points = next(n for n in names if n.endswith("entry_points.txt"))
    text = zipfile.ZipFile(installed["wheel"]).read(entry_points).decode()
    assert "[apache_airflow_provider]" in text and "[airflow.plugins]" in text and "timetable_designer = calendarmanager.plugins.timetable_designer:TimetableDesignerPlugin" in text


@pytest.fixture(scope="module")
def server(installed, tmp_path_factory):
    root = tmp_path_factory.mktemp("subpath")
    for name in ("plugins", "dags"):
        (root / name).mkdir()  # an empty plugins folder: the plugin comes from the installed package only
    (root / "pw.json").write_text(json.dumps({"admin": "adminpw"}))
    port = free_port()
    host = f"http://127.0.0.1:{port}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("AIRFLOW__CALENDARMANAGER__", "AIRFLOW__DATABASE__"))}
    env.update({
        "AIRFLOW_HOME": str(root / "home"),
        "AIRFLOW__CORE__PLUGINS_FOLDER": str(root / "plugins"),
        "AIRFLOW__CORE__DAGS_FOLDER": str(root / "dags"),
        "AIRFLOW__CORE__LOAD_EXAMPLES": "False",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS": "False",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS": "admin:ADMIN",
        "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE": str(root / "pw.json"),
        "AIRFLOW__API__BASE_URL": f"{host}{SUB}/",
        "PYTHONPATH": str(installed["site"]),
    })  # fmt: skip
    airflow = [sys.executable, "-m", "airflow"]
    subprocess.run([*airflow, "db", "migrate"], env=env, check=True, capture_output=True)
    log = open(root / "api.log", "w")
    proc = subprocess.Popen([*airflow, "api-server", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            try:
                if request(host, f"{PREFIX}/static/main.js")[0] == 200:
                    break
            except (urllib.error.URLError, ConnectionError, OSError):
                pass
            time.sleep(1)
        else:
            pytest.fail("the API server did not start:\n" + (root / "api.log").read_text()[-3000:])
        status, body = request(host, f"{SUB}/auth/token", "POST", body={"username": "admin", "password": "adminpw"})
        assert status in (200, 201), body
        yield {"host": host, "token": body["access_token"], "env": env}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()


def test_the_page_and_its_api_are_served_under_the_sub_path(server):
    host, token = server["host"], server["token"]
    status, script = request(host, f"{PREFIX}/static/main.js")
    assert status == 200 and b"AirflowPlugin" in script
    status, info = request(host, f"{PREFIX}/api/info", token=token)
    assert status == 200 and info["user"] == "admin" and info["can_edit"] is True
    assert request(host, "/timetable-designer/static/main.js")[0] == 404  # nothing at the bare root
    status, page = request(host, f"{SUB}/plugin/timetable-designer")
    assert status == 200 and f'<base href="{SUB}/"'.encode() in page  # what the page's API calls resolve against


def test_airflow_registers_the_installed_plugin_with_sub_path_urls(server):
    import airflow

    status, body = request(server["host"], f"{SUB}/api/v2/plugins", token=server["token"])
    assert status == 200
    plugin = next(p for p in body["plugins"] if p["name"] == "Timetable designer")
    assert plugin["source"].startswith("$site_packages") or "airflow-provider-calendarmanager" in plugin["source"], plugin["source"]
    assert [a["url_prefix"] for a in plugin["fastapi_apps"]] == ["/timetable-designer"]  # mounted under the root path
    assert len(plugin["timetables"]) == 4
    if tuple(int(x) for x in airflow.__version__.split(".")[:2]) >= (3, 1):  # React apps arrived in Airflow 3.1
        assert [a["bundle_url"] for a in plugin["react_apps"]] == [f"{PREFIX}/static/main.js"]


def test_other_components_load_the_installed_plugin_and_its_timetables(server):
    """What the scheduler does with a stored Dag: rebuild its timetable from the serialized form, through the plugins."""
    code = (
        "from airflow.serialization.serialized_objects import decode_timetable\n"
        "tt = decode_timetable({'__type': 'calendarmanager.timetables.named_schedule.NamedScheduleTimetable', '__var': {'name': 'nightly'}})\n"
        "print(type(tt).__module__, type(tt).__name__, '|', tt.summary)\n"
    )
    result = subprocess.run([sys.executable, "-c", code], env=server["env"], capture_output=True, text=True)
    assert "calendarmanager.timetables.named_schedule NamedScheduleTimetable | nightly (not saved)" in result.stdout, (
        result.stdout[-1500:] + result.stderr[-1500:]
    )
