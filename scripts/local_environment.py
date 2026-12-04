"""Create local-only administrator credentials without printing or replacing secrets."""

import os
import secrets
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def effective_environment(root: Path, env: Mapping[str, str]) -> dict[str, str]:
    values = {
        key: value for key, value in dotenv_values(root / ".env").items() if value is not None
    }
    return {**values, **env}


def guard_local_reset(root: Path, env: Mapping[str, str]) -> None:
    values = effective_environment(root, env)
    host = urlsplit(values.get("CAMPUS_DATABASE_URL", "sqlite://")).hostname
    if (
        values.get("CAMPUS_DEPLOYMENT") == "cloud"
        or values.get("RENDER", "").lower() == "true"
        or host not in {None, "localhost", "127.0.0.1", "::1"}
    ):
        raise RuntimeError("Remote database reset requires the authenticated demo API")


def ensure_credentials(root: Path = ROOT, env: Mapping[str, str] | None = None) -> bool:
    values = effective_environment(root, os.environ if env is None else env)
    if values.get("CAMPUS_DEPLOYMENT") == "cloud" or values.get("RENDER", "").lower() == "true":
        raise RuntimeError("Cloud credentials must be configured in the service environment")
    generated: dict[str, str] = {}
    if not values.get("CAMPUS_ADMIN_USERNAME"):
        generated["CAMPUS_ADMIN_USERNAME"] = "demo-admin"
    if not values.get("CAMPUS_ADMIN_PASSWORD"):
        generated["CAMPUS_ADMIN_PASSWORD"] = secrets.token_urlsafe(32)
    if not values.get("CAMPUS_SESSION_SECRET"):
        generated["CAMPUS_SESSION_SECRET"] = secrets.token_urlsafe(48)
    if not generated:
        return False
    target = root / ".env"
    template = root / ".env.example"
    text = (
        target.read_text(encoding="utf-8")
        if target.exists()
        else (template.read_text(encoding="utf-8") if template.exists() else "")
    )
    text = text.rstrip() + "\n\n# Generated local credentials; keep this ignored file private.\n"
    text += "".join(f"{key}={value}\n" for key, value in generated.items())
    runtime = root / ".runtime"
    runtime.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=runtime, delete=False) as file:
        file.write(text)
        temporary = Path(file.name)
    try:
        temporary.chmod(0o600)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return True


if __name__ == "__main__":
    if "--guard-reset" in sys.argv:
        guard_local_reset(ROOT, os.environ)
    elif ensure_credentials():
        print("Local administrator credentials saved in ignored .env; no credentials printed.")
