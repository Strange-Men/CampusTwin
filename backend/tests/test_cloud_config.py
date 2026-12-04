import pytest
from app.infrastructure.config import Settings
from app.infrastructure.database import database_url


def cloud_settings(**changes: object) -> Settings:
    values: dict[str, object] = {
        "deployment": "cloud",
        "database_url": (
            "postgresql://demo:NOT_A_REAL_PASSWORD@ep-example-pooler.us-west-2.aws.neon.tech/demo"
            "?sslmode=require&channel_binding=require"
        ),
        "migration_database_url": (
            "postgresql://demo:NOT_A_REAL_PASSWORD@ep-example.us-west-2.aws.neon.tech/demo"
            "?sslmode=require&channel_binding=require"
        ),
        "cors_origins": ["https://campustwin-test.pages.dev"],
        "admin_password": "TEST_ONLY_NOT_A_DEPLOYED_PASSWORD",
        "session_secret": "TEST_ONLY_SESSION_SECRET_WITH_32_CHARACTERS",
        **changes,
    }
    return Settings(_env_file=None, **values)


def test_neon_runtime_and_direct_migration_configuration() -> None:
    settings = cloud_settings()
    settings.validate_runtime()
    assert settings.cloud
    assert "-pooler." not in settings.migration_url
    assert database_url(settings.database_url).startswith("postgresql+psycopg://")
    assert "NOT_A_REAL_PASSWORD" not in repr(settings)
    assert "TEST_ONLY_NOT_A_DEPLOYED_PASSWORD" not in repr(settings)


@pytest.mark.parametrize(
    "changes",
    [
        {"migration_database_url": None},
        {"database_url": "sqlite:///temporary.db"},
        {"database_url": "postgresql://demo:secret@ep-example-pooler.aws.neon.tech/demo"},
        {"database_url": "postgresql://demo:secret@wrong.example/demo?sslmode=require"},
        {
            "migration_database_url": "postgresql://demo:secret@ep-other.aws.neon.tech/demo?sslmode=require"
        },
        {"cors_origins": []},
        {"cors_origins": ["*"]},
        {"cors_origins": ["http://campustwin-test.pages.dev"]},
        {"cors_origins": ["https://campustwin-test.pages.dev/"]},
        {"cors_origins": ["https://campustwin-test.pages.dev.evil.example"]},
        {"admin_password": "short"},
        {"session_secret": "short"},
    ],
)
def test_missing_or_unsafe_cloud_configuration_fails_without_secret_values(
    changes: dict[str, object],
) -> None:
    settings = cloud_settings(**changes)
    with pytest.raises(RuntimeError) as exc:
        settings.validate_runtime()
    assert "NOT_A_REAL_PASSWORD" not in str(exc.value)
    assert "postgresql://" not in str(exc.value)
    assert "TEST_ONLY_NOT_A_DEPLOYED_PASSWORD" not in str(exc.value)


def test_render_cannot_silently_use_local_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RENDER", "true")
    settings = Settings(_env_file=None, database_url="sqlite:///temporary.db")
    assert settings.cloud
    with pytest.raises(RuntimeError):
        settings.validate_runtime()


def test_local_sqlite_remains_supported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RENDER", raising=False)
    settings = Settings(_env_file=None, deployment="local", database_url="sqlite:///demo.db")
    settings.validate_runtime()
    assert not settings.cloud
    assert settings.migration_url == "sqlite:///demo.db"


def test_render_process_refuses_sqlite_before_creating_database(tmp_path) -> None:
    import os
    import subprocess
    import sys

    target = tmp_path / "must-not-exist.db"
    env = os.environ.copy()
    env.update(
        RENDER="true",
        CAMPUS_DATABASE_URL=f"sqlite:///{target.as_posix()}",
        CAMPUS_MIGRATION_DATABASE_URL="",
    )
    result = subprocess.run(
        [sys.executable, "-c", "from app.main import app"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "CAMPUS_MIGRATION_DATABASE_URL" in result.stderr
    assert not target.exists()
