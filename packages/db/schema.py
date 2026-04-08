from pathlib import Path

import psycopg

from packages.config.settings import Settings


def schema_file_path() -> Path:
    return Path(__file__).resolve().parents[2] / "infra" / "sql" / "001_mvp_schema.sql"


def load_schema_sql() -> str:
    return schema_file_path().read_text(encoding="utf-8")


def apply_schema(settings: Settings) -> None:
    with psycopg.connect(settings.postgres_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(load_schema_sql())
