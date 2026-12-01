"""SQLITE CONNECTION, SCHEMA AND TRANSACTIONS (ONE TRANSACTION PER COMMAND, NFR-08)."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from importlib import resources
from pathlib import Path

TIME_FORMAT = "%Y-%m-%d %H:%M"

# COLUMNS ADDED AFTER V1.1 (CR-01). OLD FILES GET THEM AT START, NEW FILES HAVE THEM IN schema.sql
ADDED_COLUMNS = [
    ("reservations", "extended_at", "TEXT"),
    ("audit_log", "note", "TEXT"),
]


def to_db(moment: datetime | None) -> str | None:
    return None if moment is None else moment.strftime(TIME_FORMAT)


def from_db(text: str | None) -> datetime | None:
    return None if text is None else datetime.strptime(text, TIME_FORMAT)


class Database:
    def __init__(self, path: str | Path = ":memory:") -> None:
        # isolation_level=None: WE OPEN AND CLOSE TRANSACTIONS OURSELVES
        self.conn = sqlite3.connect(str(path), isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._depth = 0

    def init_schema(self) -> None:
        sql = resources.files("errs").joinpath("schema.sql").read_text(encoding="utf-8")
        self.conn.executescript(sql)
        self._migrate()

    def _migrate(self) -> None:
        # CR-01 RISK 1: A DATABASE FILE FROM V1.0 / V1.1 DOES NOT HAVE THE NEW COLUMNS YET
        for table, column, kind in ADDED_COLUMNS:
            existing = {row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """OUTER CALL = BEGIN/COMMIT. NESTED CALL = SAVEPOINT, SO A FAILED INNER PART ROLLS BACK ALONE.

        NEEDED BECAUSE record_return() CALLS change_status() INSIDE ITS OWN TRANSACTION (DESIGN 6.2).
        """
        self._depth += 1
        savepoint = f"sp_{self._depth}"
        if self._depth == 1:
            self.conn.execute("BEGIN")
        else:
            self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            yield self.conn
        except BaseException:
            if self._depth == 1:
                self.conn.execute("ROLLBACK")
            else:
                self.conn.execute(f"ROLLBACK TO {savepoint}")
                self.conn.execute(f"RELEASE {savepoint}")
            raise
        else:
            if self._depth == 1:
                self.conn.execute("COMMIT")
            else:
                self.conn.execute(f"RELEASE {savepoint}")
        finally:
            self._depth -= 1

    def close(self) -> None:
        self.conn.close()
