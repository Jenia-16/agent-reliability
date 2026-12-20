"""Load local PostgreSQL settings without mutating the process environment."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL


@dataclass(frozen=True)
class DatabaseSettings:
    """Validated connection settings with credentials omitted from repr."""

    password: str = field(repr=False)
    host: str = "127.0.0.1"
    port: int = 5433
    database: str = "shopsphere"
    username: str = field(default="shopsphere", repr=False)

    def __post_init__(self) -> None:
        for key, value in (
            ("POSTGRES_PASSWORD", self.password),
            ("POSTGRES_HOST", self.host),
            ("POSTGRES_DB", self.database),
            ("POSTGRES_USER", self.username),
        ):
            if not value.strip() or "\x00" in value:
                raise ValueError(f"Invalid or missing {key}")
        if not 1 <= self.port <= 65535:
            raise ValueError("Invalid POSTGRES_PORT")

    def url(self) -> URL:
        """Pass raw password characters to SQLAlchemy without URL interpolation."""
        return URL.create(
            "postgresql+psycopg",
            username=self.username,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.database,
        )


def load_settings(
    environ: Mapping[str, str] | None = None, env_file: Path = Path(".env")
) -> DatabaseSettings:
    """Read the project's local file, then apply process overrides."""
    values = dotenv_values(env_file, interpolate=False)
    values.update(os.environ if environ is None else environ)
    port = values.get("POSTGRES_PORT", "5433")
    if not port or not port.isascii() or not port.isdecimal() or len(port) > 5:
        raise ValueError("Invalid POSTGRES_PORT")
    return DatabaseSettings(
        password=values.get("POSTGRES_PASSWORD") or "",
        host=values.get("POSTGRES_HOST", "127.0.0.1") or "",
        port=int(port),
        database=values.get("POSTGRES_DB", "shopsphere") or "",
        username=values.get("POSTGRES_USER", "shopsphere") or "",
    )
