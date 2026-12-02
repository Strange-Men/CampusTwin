"""Cross-platform project lifecycle. Run from any working directory."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
RUNTIME = ROOT / ".runtime"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(args: list[str], cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(args), flush=True)
    subprocess.run(
        args,
        cwd=cwd,
        env=env,
        check=True,
        shell=os.name == "nt" and args[0].endswith(".cmd"),
    )


def pnpm(*args: str) -> list[str]:
    executable = shutil.which("pnpm")
    if executable is None:
        raise RuntimeError("pnpm is missing. Install pnpm 11.25.0 first.")
    return [executable, *args]


def uv(*args: str) -> list[str]:
    executable = shutil.which("uv")
    return [executable, *args] if executable else [sys.executable, "-m", "uv", *args]


def initialize(reset: bool = False, env: dict[str, str] | None = None) -> None:
    run([str(PYTHON), "-m", "alembic", "upgrade", "head"], BACKEND, env)
    run(
        [str(PYTHON), "-m", "app.services.seed", *(["--reset"] if reset else [])],
        BACKEND,
        env,
    )


def stop() -> None:
    import psutil

    record = RUNTIME / "processes.json"
    if not record.exists():
        print("No managed development processes.")
        return
    for entry in json.loads(record.read_text()):
        try:
            proc = psutil.Process(entry["pid"])
            if abs(proc.create_time() - entry["created"]) > 0.1:
                print("PID reused; skipped", entry["pid"])
                continue
            for child in proc.children(recursive=True):
                child.terminate()
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except psutil.TimeoutExpired:
                proc.kill()
        except psutil.NoSuchProcess:
            pass
    record.unlink()
    print("Managed development processes stopped.")


def start() -> None:
    import psutil

    if (RUNTIME / "processes.json").exists():
        raise RuntimeError("Managed processes already recorded. Run stop before start.")
    for port in (8000, 5173):
        import socket

        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(f"Port {port} is already occupied; no processes started.")
    initialize()
    commands = [
        (
            [
                str(PYTHON),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            BACKEND,
            "backend",
        ),
        (
            [
                shutil.which("node") or "node",
                str(ROOT / "frontend/node_modules/vite/bin/vite.js"),
                "--host",
                "127.0.0.1",
                "--strictPort",
            ],
            ROOT / "frontend",
            "frontend",
        ),
    ]
    records = []
    RUNTIME.mkdir(exist_ok=True)
    try:
        for command, cwd, name in commands:
            with (RUNTIME / f"{name}.log").open("a", encoding="utf-8") as log:
                proc = subprocess.Popen(
                    command,
                    cwd=cwd,
                    stdout=log,
                    stderr=log,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    start_new_session=os.name != "nt",
                )
            records.append({"pid": proc.pid, "created": psutil.Process(proc.pid).create_time()})
            (RUNTIME / "processes.json").write_text(json.dumps(records), encoding="utf-8")
        for endpoint in (
            "http://127.0.0.1:8000/api/v1/health",
            "http://127.0.0.1:5173",
        ):
            for _ in range(100):
                try:
                    with urllib.request.urlopen(endpoint, timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.3)
            else:
                raise RuntimeError(f"Startup failed: {endpoint}; inspect .runtime logs")
    except BaseException:
        stop()
        raise
    print("CampusTwin ready: http://127.0.0.1:5173/overview | API: http://127.0.0.1:8000/docs")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["setup", "start", "stop", "reset", "check", "serve-api", "openapi"],
    )
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.command == "setup":
        run(uv("sync", "--project", "backend", "--python", "3.12", "--frozen"))
        run(pnpm("install", "--frozen-lockfile"))
        initialize()
    elif args.command == "start":
        start()
    elif args.command == "stop":
        stop()
    elif args.command == "reset":
        initialize(reset=True)
    elif args.command == "serve-api":
        env = os.environ.copy()
        if args.test:
            RUNTIME.mkdir(exist_ok=True)
            env["CAMPUS_DATABASE_URL"] = f"sqlite:///{(RUNTIME / 'e2e.db').as_posix()}"
            initialize(reset=True, env=env)
        run(
            [
                str(PYTHON),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            BACKEND,
            env,
        )
    elif args.command == "check":
        for operation in (["check"], ["format", "--check"]):
            run(
                [
                    str(PYTHON),
                    "-m",
                    "ruff",
                    *operation,
                    "--config",
                    "backend/pyproject.toml",
                    "backend",
                    "scripts",
                ]
            )
        for command in (
            [str(PYTHON), "-m", "mypy", "app"],
            [str(PYTHON), "-m", "pytest", "-q"],
        ):
            run(command, BACKEND)
        for task in ("lint", "typecheck", "test", "build", "format:check", "test:e2e"):
            run(pnpm(task))
    elif args.command == "openapi":
        run(
            [
                str(PYTHON),
                str(ROOT / "scripts/export_openapi.py"),
                *(["--check"] if args.test else []),
            ],
            BACKEND,
        )


if __name__ == "__main__":
    # Lifecycle commands need psutil from the locked development environment.
    if (
        len(sys.argv) > 1
        and sys.argv[1] in {"start", "stop"}
        and Path(sys.executable).resolve() != PYTHON.resolve()
    ):
        raise SystemExit(
            subprocess.call([str(PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]])
        )
    try:
        main()
    except (subprocess.CalledProcessError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
