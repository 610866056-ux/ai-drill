from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from packages.config.settings import Settings


class DatabaseUnavailableError(RuntimeError):
    pass


class BaseRepository:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _connect(self) -> psycopg.Connection:
        try:
            return psycopg.connect(self.settings.postgres_dsn, autocommit=False)
        except Exception as exc:
            raise DatabaseUnavailableError(str(exc)) from exc

    @staticmethod
    def _to_jsonb(value: Any) -> Jsonb:
        return Jsonb(value)
