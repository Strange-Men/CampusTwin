"""Verify an isolated, disposable Compose project against real API/DB/browser gates."""

import json
import os
import shutil
import socket
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "campustwin-verify-" + uuid4().hex[:12]
REPORT = ROOT / ".runtime/verify-compose.json"
ADMIN_PASSWORD = "TEST_ONLY_CAMPUS_ADMIN_PASSWORD_12345"
SESSION_SECRET = "TEST_ONLY_CAMPUS_SESSION_SECRET_1234567890"
COMPOSE_ENV = {
    **os.environ,
    "CAMPUS_ADMIN_USERNAME": "demo-admin",
    "CAMPUS_ADMIN_PASSWORD": ADMIN_PASSWORD,
    "CAMPUS_SESSION_SECRET": SESSION_SECRET,
    **{f"CAMPUS_{name}_LIMIT": "10000" for name in ("LOGIN", "WRITE", "RESET", "READ")},
}
TOKEN = ""


def compose(*args: str, capture: bool = False) -> str:
    command = ["docker", "compose", "-p", PROJECT, *args]
    print("+", " ".join(command), flush=True)
    result = subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        text=True,
        encoding="utf-8",
        capture_output=capture,
        env=COMPOSE_ENV,
    )
    return result.stdout if capture else ""


def api(path: str, data: dict[str, object] | None = None, expected: int = 200) -> object:
    request = urllib.request.Request(
        "http://127.0.0.1:5173/api/v1" + path,
        data=json.dumps(data).encode() if data else None,
        headers={
            "Content-Type": "application/json",
            **({"Authorization": "Bearer " + TOKEN} if TOKEN else {}),
            **({"X-Campus-Confirm": "reset"} if data and data.get("action") == "reset" else {}),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status, body = response.status, json.load(response)
    except urllib.error.HTTPError as error:
        status, body = error.code, json.load(error)
    assert status == expected, (status, body)
    return body["data"] if status == 200 else body["error"]


def operation(**values: object) -> dict[str, object]:
    return {"operation_id": str(uuid4()), **values}


def database() -> dict[str, object]:
    script = """
import json, sqlite3
c = sqlite3.connect('/data/campustwin.db')
tables = ['buildings', 'devices', 'telemetry', 'energy_readings',
          'navigation_nodes', 'navigation_edges', 'alerts', 'emergency_events', 'simulation_runs']
print(json.dumps(dict(
    counts={t: c.execute('SELECT COUNT(*) FROM ' + t).fetchone()[0] for t in tables},
    revision=c.execute('SELECT version_num FROM alembic_version').fetchone()[0],
    foreign_key_errors=c.execute('PRAGMA foreign_key_check').fetchall())))
"""
    return json.loads(
        compose("exec", "-T", "backend", ".venv/bin/python", "-c", script, capture=True)
    )


def main() -> None:
    global TOKEN
    ROOT.joinpath(".runtime").mkdir(exist_ok=True)
    assert shutil.which("docker"), "Docker Engine + Compose v2 are required"
    assert not ROOT.joinpath(".runtime/processes.json").exists(), (
        "Stop managed services before verification"
    )
    for port in (8000, 5173):
        with socket.socket() as connection:
            assert connection.connect_ex(("127.0.0.1", port)) != 0, f"Port {port} occupied"
    report: dict[str, object] = {"version": "0.9.0", "source": "simulator", "project": PROJECT}
    owned = False
    try:
        owned = True
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "180")
        report["health"] = api("/health")
        api("/simulator/actions", operation(action="step"), expected=401)
        login = api("/auth/login", {"username": "demo-admin", "password": ADMIN_PASSWORD})
        TOKEN = login["token"]
        report["access_control"] = True
        with urllib.request.urlopen("http://127.0.0.1:8000/openapi.json") as response:
            schema = json.load(response)
        assert schema == json.loads(ROOT.joinpath("docs/openapi.json").read_text(encoding="utf-8"))
        report["openapi_contract"] = True
        with urllib.request.urlopen("http://127.0.0.1:5173/") as response:
            html = response.read().decode()
        assert "/assets/" in html and "/@vite/client" not in html
        report["production_assets"] = True
        baseline = database()
        assert baseline["counts"] == dict(
            buildings=6,
            devices=12,
            telemetry=306,
            energy_readings=288,
            navigation_nodes=280,
            navigation_edges=584,
            alerts=0,
            emergency_events=0,
            simulation_runs=0,
        ), baseline
        assert baseline["revision"] == "0005" and not baseline["foreign_key_errors"]
        report["baseline"] = baseline
        assert api("/buildings/bld-library")["occupancy"] == 320
        crowd = operation(mode="trigger")
        first = api("/demo/scenarios/D02", crowd)
        assert api("/demo/scenarios/D02", crowd) == first
        api("/demo/scenarios/D02", {**crowd, "mode": "recover"}, expected=409)
        alert_id = first["alert_ids"][0]
        api(
            "/alerts/" + alert_id + "/actions", {"action": "acknowledge", "note": "Compose验收确认"}
        )
        api(
            "/alerts/" + alert_id + "/actions",
            {"action": "resolve", "note": "风险仍在"},
            expected=409,
        )
        api("/demo/scenarios/D02", operation(mode="recover"))
        api("/alerts/" + alert_id + "/actions", {"action": "resolve", "note": "风险解除后关闭"})
        assert api("/alerts/" + alert_id)["status"] == "resolved"
        api("/demo/scenarios/D03", operation(mode="trigger"))
        energy = api("/energy?building_id=bld-library")
        assert energy["anomalies"][0]["ratio"] == 2 and energy["anomalies"][0]["unit"] == "kWh"
        api("/demo/scenarios/D04", operation(mode="trigger"))
        assert len(api("/devices?status=fault")) == 2
        fire_command = operation(risk_radius=30)
        fire = api("/demo/scenarios/D05", fire_command)
        assert api("/demo/scenarios/D05", fire_command) == fire
        assert (
            fire["run"]["result"]["outcome"] == "reachable"
            and fire["run"]["result"]["distance_m"] > 0
        )
        guide = api("/guide")
        assert len(guide["stops"]) == 6 and guide["blocked_legs"] > 0
        before = api("/snapshot")
        compose("restart", "backend")
        compose("up", "-d", "--wait", "--wait-timeout", "180")
        assert api("/snapshot") == before
        report["restart_persistence"] = True
        compose("down")
        compose("up", "-d", "--wait", "--wait-timeout", "180")
        assert api("/snapshot") == before
        report["volume_persistence"] = True
        api("/simulator/actions", operation(action="reset"))
        assert database() == baseline
        assert api("/guide")["blocked_legs"] == 0
        report["reset_foreign_keys"] = True
        node = shutil.which("node")
        assert node
        subprocess.run(
            [
                node,
                str(ROOT / "node_modules/@playwright/test/cli.js"),
                "test",
                "--config",
                "playwright.external.config.ts",
            ],
            cwd=ROOT,
            check=True,
            env=COMPOSE_ENV,
        )
        report["production_browser_regression"] = True
        api("/simulator/actions", operation(action="reset"))
        assert database() == baseline
        report["success"] = True
    except Exception as error:
        report["failure"] = str(error)
        compose("logs", "--tail", "80")
        raise
    finally:
        if owned:
            compose("down", "--volumes")
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "COMPOSE VERIFIED: build, health, API/DB, replay/conflict, "
        "restart/volume persistence, reset and production browsers",
        flush=True,
    )


if __name__ == "__main__":
    main()
