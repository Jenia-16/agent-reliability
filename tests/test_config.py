"""Isolated database configuration checks."""

from pathlib import Path

import pytest

from agent_reliability.config import DatabaseSettings, load_settings


def test_local_defaults(tmp_path: Path) -> None:
    settings = load_settings({"POSTGRES_PASSWORD": "synthetic"}, tmp_path / ".env")
    assert settings.host == "127.0.0.1"
    assert settings.port == 5433
    assert settings.database == settings.username == "shopsphere"


def test_explicit_environment_wins(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    data = "POSTGRES_USER=file_user\nPOSTGRES_PASSWORD=file_secret\nPOSTGRES_PORT=6000"
    path.write_text(data, encoding="utf-8")
    settings = load_settings(
        {
            "POSTGRES_HOST": "db",
            "POSTGRES_DB": "example",
            "POSTGRES_PASSWORD": "override",
            "POSTGRES_PORT": "5432",
        },
        path,
    )
    assert settings == DatabaseSettings("override", "db", 5432, "example", "file_user")
    assert path.read_text(encoding="utf-8") == data


@pytest.mark.parametrize("password", [None, "", "   "])
def test_password_required(tmp_path: Path, password: str | None) -> None:
    env = {} if password is None else {"POSTGRES_PASSWORD": password}
    with pytest.raises(ValueError, match="POSTGRES_PASSWORD"):
        load_settings(env, tmp_path / ".env")


@pytest.mark.parametrize("port", ["", "x", "0", "-1", "65536", "1.5", "5_433"])
def test_invalid_port(tmp_path: Path, port: str) -> None:
    with pytest.raises(ValueError, match="POSTGRES_PORT"):
        load_settings(
            {"POSTGRES_PASSWORD": "synthetic", "POSTGRES_PORT": port}, tmp_path / ".env"
        )


@pytest.mark.parametrize("key", ["POSTGRES_HOST", "POSTGRES_USER", "POSTGRES_DB"])
def test_blank_setting(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match=key):
        load_settings({"POSTGRES_PASSWORD": "synthetic", key: " "}, tmp_path / ".env")


def test_special_password(tmp_path: Path) -> None:
    secret = "  @:/?#%+& $\u007bPATH} \\ !  "
    path = tmp_path / ".env"
    path.write_text(f"POSTGRES_PASSWORD='{secret}'\n", encoding="utf-8")
    settings = load_settings({}, path)
    url = settings.url()
    assert url.drivername == "postgresql+psycopg"
    assert url.password == secret
    assert secret not in repr(settings)
    assert secret not in str(url)
    assert secret not in repr(url)
