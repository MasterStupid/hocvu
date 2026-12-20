"""PostgreSQL connections (with bounded thread-safe pooling) and SQL dialect boundary for conversation storage."""
from __future__ import annotations

from collections import deque
import os
import re
import threading


class StorageUnavailable(RuntimeError):
    pass


_POOL_LOCK = threading.Lock()
_IDLE_POOLS: dict[str, deque] = {}
_MAX_IDLE_PER_DSN = 10


class _PooledPgConnection:
    """Thin proxy around a psycopg Connection that returns healthy connections to a bounded idle pool on close()."""

    def __init__(self, raw, dsn_key: str):
        self._raw = raw
        self._dsn_key = dsn_key
        self._released = False

    def __getattr__(self, name):
        return getattr(self._raw, name)

    def close(self) -> None:
        if self._released:
            return
        self._released = True
        raw = self._raw
        # Never pool autocommit connections (e.g. session-level pg_advisory_lock holders):
        # closing them must release session locks immediately.
        if getattr(raw, "closed", True) or getattr(raw, "broken", False) or getattr(raw, "autocommit", False):
            try:
                raw.close()
            except Exception:
                pass
            return
        try:
            raw.rollback()
        except Exception:
            try:
                raw.close()
            except Exception:
                pass
            return
        with _POOL_LOCK:
            bucket = _IDLE_POOLS.setdefault(self._dsn_key, deque())
            if len(bucket) < _MAX_IDLE_PER_DSN:
                bucket.append(raw)
                return
        try:
            raw.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self._raw.commit()
            else:
                self._raw.rollback()
        finally:
            self.close()


def connect_database():
    """Credentials stay in the process; reuse healthy pooled connections instead of opening a new TCP+TLS socket per query."""
    import psycopg

    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise StorageUnavailable("Chưa cấu hình PostgreSQL. Không chuyển sang lưu cục bộ.")

    while True:
        candidate = None
        with _POOL_LOCK:
            bucket = _IDLE_POOLS.get(dsn)
            if bucket:
                candidate = bucket.pop()
        if candidate is None:
            break
        if not getattr(candidate, "closed", True) and not getattr(candidate, "broken", False):
            try:
                candidate.execute("SELECT 1")
                candidate.rollback()
                return _PooledPgConnection(candidate, dsn)
            except Exception:
                try:
                    candidate.close()
                except Exception:
                    pass

    try:
        raw = psycopg.connect(dsn, connect_timeout=10)
        return _PooledPgConnection(raw, dsn)
    except psycopg.Error:
        raise StorageUnavailable("Không kết nối được PostgreSQL. Không chuyển sang lưu cục bộ.") from None


class DatabaseRow(dict):
    """Support the existing store's positional authorization and named results."""

    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def row_factory(cursor):
    names = [column.name for column in cursor.description or ()]
    return lambda values: DatabaseRow(zip(names, values))


def conversation_sql(sql: str) -> str:
    """Translate only our static SQL, never interpolating caller values."""
    if sql.strip() in {"BEGIN", "BEGIN IMMEDIATE"}:
        # psycopg starts the transaction itself before this first statement.
        return "SELECT 1"
    sql = sql.replace(
        "strftime('%Y-%m-%dT%H:%M:%fZ', 'now')",
        """to_char(clock_timestamp() AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')""",
    )
    ignore = "INSERT OR IGNORE INTO closed_sessions" in sql
    sql = sql.replace("INSERT OR IGNORE", "INSERT")
    for table in ("turns", "session_owners", "closed_sessions", "runtime_authoring_queue"):
        sql = re.sub(rf"\b{table}\b", f"hv_{table}", sql)
    sql = sql.replace("?", "%s")
    if ignore:
        sql += " ON CONFLICT DO NOTHING"
    return sql


class ConversationCursor:
    def __init__(self, connection):
        self.connection = connection
        self.cursor = connection.raw.cursor(row_factory=row_factory)
        self.lastrowid = None

    def execute(self, sql, params=()):
        # Lock before reading/creating ownership, testing a tombstone, or saving
        # a turn. All instances use the same per-session transaction lock.
        if params and re.search(
            r"WHERE\s+session_id\s*=|closed_sessions\s*\(session_id\)|INSERT\s+INTO\s+turns\s*\(",
            sql, re.I,
        ):
            self.connection.lock_session(str(params[0]))
        returning = bool(re.search(r"INSERT\s+INTO\s+turns\s*\(", sql, re.I))
        translated = conversation_sql(sql)
        if returning:
            translated += " RETURNING id"
        self.cursor.execute(translated, params)
        if returning:
            self.lastrowid = self.cursor.fetchone()[0]
        return self

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


class ConversationConnection:
    """Small adapter so both stores share evidence, context and ownership rules."""

    row_factory = None

    def __init__(self, raw):
        self.raw = raw
        self._locked = set()

    def lock_session(self, session_id):
        if session_id not in self._locked:
            self.raw.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                ("hocvu-history:" + session_id,),
            )
            self._locked.add(session_id)

    def cursor(self):
        return ConversationCursor(self)

    def execute(self, sql, params=()):
        return self.cursor().execute(sql, params)

    def commit(self):
        self.raw.commit()
        self._locked.clear()

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        if kind is None:
            self.commit()
        else:
            self.raw.rollback()
            self._locked.clear()
