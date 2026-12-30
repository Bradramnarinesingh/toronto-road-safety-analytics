"""Environment-based configuration for Toronto Road Safety Analytics.

Never hardcodes database credentials or cloud project identifiers.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    repo_root: Path
    raw_data_dir: Path
    processed_dir: Path
    sql_dir: Path
    manifest_path: Path
    pghost: str
    pgport: int
    pgdatabase: str
    pguser: str
    pgpassword: str
    database_url: str | None

    @property
    def pg_conninfo(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"host={self.pghost} port={self.pgport} dbname={self.pgdatabase} "
            f"user={self.pguser} password={self.pgpassword}"
        )

    @property
    def ogr_pg_dsn(self) -> str:
        return (
            f"PG:host={self.pghost} port={self.pgport} dbname={self.pgdatabase} "
            f"user={self.pguser} password={self.pgpassword}"
        )


def load_settings() -> Settings:
    raw_dir = Path(os.environ.get("RAW_DATA_DIR", REPO_ROOT / "data" / "raw"))
    processed_dir = Path(os.environ.get("PROCESSED_DIR", REPO_ROOT / "data" / "processed"))
    return Settings(
        repo_root=REPO_ROOT,
        raw_data_dir=raw_dir,
        processed_dir=processed_dir,
        sql_dir=REPO_ROOT / "sql",
        manifest_path=REPO_ROOT / "data" / "manifest.json",
        pghost=os.environ.get("PGHOST", "localhost"),
        pgport=int(os.environ.get("PGPORT", "5432")),
        pgdatabase=os.environ.get("PGDATABASE", "toronto_road_safety"),
        pguser=os.environ.get("PGUSER", "postgres"),
        pgpassword=os.environ.get("PGPASSWORD", ""),
        database_url=os.environ.get("DATABASE_URL"),
    )
