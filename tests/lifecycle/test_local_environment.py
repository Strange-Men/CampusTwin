import importlib.util
from pathlib import Path

import pytest
from dotenv import dotenv_values

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/local_environment.py"
SPEC = importlib.util.spec_from_file_location("campus_local_environment", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_generated_credentials_are_private_and_not_overwritten(tmp_path: Path, capsys) -> None:
    (tmp_path / ".env.example").write_text("CAMPUS_DEPLOYMENT=local\n", encoding="utf-8")
    assert MODULE.ensure_credentials(tmp_path, {})
    values = dotenv_values(tmp_path / ".env")
    assert values["CAMPUS_ADMIN_USERNAME"] == "demo-admin"
    assert len(values["CAMPUS_ADMIN_PASSWORD"]) >= 20
    assert len(values["CAMPUS_SESSION_SECRET"]) >= 32
    before = (tmp_path / ".env").read_bytes()
    assert not MODULE.ensure_credentials(tmp_path, {})
    assert (tmp_path / ".env").read_bytes() == before
    assert not capsys.readouterr().out


def test_environment_credentials_are_not_copied_to_disk(tmp_path: Path) -> None:
    supplied = {
        "CAMPUS_ADMIN_USERNAME": "demo-admin",
        "CAMPUS_ADMIN_PASSWORD": "TEST_ONLY_EXISTING_PASSWORD_12345",
        "CAMPUS_SESSION_SECRET": "TEST_ONLY_EXISTING_SESSION_SECRET_1234567",
    }
    assert not MODULE.ensure_credentials(tmp_path, supplied)
    assert not (tmp_path / ".env").exists()


@pytest.mark.parametrize("values", [
    {"CAMPUS_DEPLOYMENT": "cloud"},
    {"RENDER": "true"},
    {"CAMPUS_DATABASE_URL": "postgresql://placeholder:NOT_REAL@ep-test.aws.neon.tech/demo"},
])
def test_cloud_reset_is_rejected_before_mutation(tmp_path: Path, values: dict[str, str]) -> None:
    with pytest.raises(RuntimeError):
        MODULE.guard_local_reset(tmp_path, values)
    assert not (tmp_path / ".env").exists()


def test_loopback_and_sqlite_reset_still_allowed(tmp_path: Path) -> None:
    for url in ("sqlite:///local.db", "postgresql://test@127.0.0.1:55432/test"):
        MODULE.guard_local_reset(tmp_path, {"CAMPUS_DATABASE_URL": url})
