"""
Gestión de conexiones, pool PostgreSQL / SQLite y adaptadores de compatibilidad.
"""
import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv(override=True)

SANTIAGO_TZ = ZoneInfo("America/Santiago")

def now_santiago_iso() -> str:
    """Retorna la fecha y hora actual en zona horaria America/Santiago en formato ISO-8601 estricto."""
    return datetime.now(SANTIAGO_TZ).replace(microsecond=0).isoformat()

def sanitize_phone(phone: str) -> str:
    """Sanitiza y normaliza un número telefónico eliminando caracteres no numéricos."""
    return "".join(c for c in phone if c.isdigit())

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2 import pool
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sandbox.db")
DATABASE_URL = os.getenv("DATABASE_URL", "")

# --- Clases de Adaptabilidad PostgreSQL / SQLite ---

class RowDict(dict):
    """Permite acceso como diccionario ('row[\"key\"]'), como dict(row) y por índice ('row[0]')."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._keys = list(self.keys())

    def __getitem__(self, item):
        if isinstance(item, int):
            if 0 <= item < len(self._keys):
                return self[self._keys[item]]
            raise IndexError("Row index out of range")
        return super().__getitem__(item)

class PostgresCursorWrapper:
    def __init__(self, cursor):
        self._cursor = cursor
        self.lastrowid = None

    @property
    def rowcount(self):
        return getattr(self._cursor, "rowcount", -1)

    def __getattr__(self, name):
        return getattr(self._cursor, name)

    def execute(self, query: str, params=None):
        clean_query = query.strip().replace("?", "%s")
        is_insert = clean_query.upper().startswith("INSERT INTO")
        has_returning = "RETURNING" in clean_query.upper()

        # Si es un INSERT sin RETURNING id, inyectamos RETURNING id para emular cursor.lastrowid
        tables_with_id = [
            "clients_orders", "message_logs", "chat_messages",
            "system_alerts", "managed_groups", "workflow_stages",
            "broadcast_groups", "broadcast_templates", "broadcast_dispatches"
        ]
        needs_returning = is_insert and not has_returning and any(tbl in clean_query.lower() for tbl in tables_with_id)

        if needs_returning:
            clean_query += " RETURNING id"
            if params is not None:
                self._cursor.execute(clean_query, params)
            else:
                self._cursor.execute(clean_query)
            try:
                row = self._cursor.fetchone()
                if row:
                    self.lastrowid = row.get("id") if isinstance(row, dict) else row[0]
            except Exception:
                self.lastrowid = None
        else:
            if params is not None:
                self._cursor.execute(clean_query, params)
            else:
                self._cursor.execute(clean_query)

        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return RowDict(row)

    def fetchall(self):
        rows = self._cursor.fetchall()
        return [RowDict(r) for r in rows]

    def close(self):
        return self._cursor.close()

    def __iter__(self):
        for r in self._cursor:
            yield RowDict(r)

class PostgresConnectionWrapper:
    def __init__(self, conn, pool_ref=None):
        self._conn = conn
        self._pool = pool_ref
        self._closed = False

    def cursor(self):
        return PostgresCursorWrapper(self._conn.cursor(cursor_factory=RealDictCursor))

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._pool is not None:
            try:
                self._pool.putconn(self._conn)
            except Exception:
                pass
        else:
            try:
                self._conn.close()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            try:
                self.rollback()
            except Exception:
                pass
        self.close()

_PG_POOL = None

def get_pg_pool():
    global _PG_POOL
    if _PG_POOL is None or getattr(_PG_POOL, "closed", True):
        db_url = os.getenv("DATABASE_URL", DATABASE_URL)
        if HAS_PSYCOPG2 and db_url and db_url.startswith("postgres"):
            try:
                max_c = max(3, int(os.getenv("DB_POOL_MAXCONN", "15")))
                _PG_POOL = pool.ThreadedConnectionPool(minconn=2, maxconn=max_c, dsn=db_url)
            except Exception as e:
                print(f"[DB POOL ERROR] Could not create ThreadedConnectionPool: {e}")
                _PG_POOL = None
    return _PG_POOL

def get_db():
    """Retorna una conexión pooled a PostgreSQL si está configurado y accesible; de lo contrario recurre a SQLite."""
    pg_pool = get_pg_pool()
    if pg_pool is not None:
        try:
            raw_conn = pg_pool.getconn()
            return PostgresConnectionWrapper(raw_conn, pool_ref=pg_pool)
        except Exception as e:
            print("[DB POOL GETCONN] Pool agotado o error, usando conexión directa o SQLite:", e)
            db_url = os.getenv("DATABASE_URL", DATABASE_URL)
            try:
                raw_conn = psycopg2.connect(db_url)
                return PostgresConnectionWrapper(raw_conn, pool_ref=None)
            except Exception as e2:
                print("[DB FALLBACK] No se pudo conectar a PostgreSQL, usando SQLite local:", e2)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = lambda cur, row: RowDict((col[0], row[idx]) for idx, col in enumerate(cur.description))
    return conn

def is_using_postgres() -> bool:
    """Indica si el sistema está operando sobre PostgreSQL."""
    pg_pool = get_pg_pool()
    if pg_pool is not None:
        return True
    db_url = os.getenv("DATABASE_URL", DATABASE_URL)
    if HAS_PSYCOPG2 and db_url and db_url.startswith("postgres"):
        try:
            with psycopg2.connect(db_url, connect_timeout=2) as conn:
                return True
        except Exception:
            return False
    return False

def ensure_postgres_databases_exist():
    """Verifica y crea las bases de datos (saas_crm y evolution_api) si no existen aún en PostgreSQL."""
    db_url = os.getenv("DATABASE_URL", DATABASE_URL)
    if not (HAS_PSYCOPG2 and db_url and db_url.startswith("postgres")):
        return
    try:
        from urllib.parse import urlparse
        parsed = urlparse(db_url)
        target_db = parsed.path.lstrip("/") or "saas_crm"
        evo_db = os.getenv("POSTGRES_EVO_DB", "evolution_api")

        admin_dsn = f"postgresql://{parsed.username}:{parsed.password}@{parsed.hostname}:{parsed.port or 5432}/postgres"
        conn = psycopg2.connect(admin_dsn)
        conn.autocommit = True
        cur = conn.cursor()

        for db_name in [target_db, evo_db]:
            if not db_name:
                continue
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{db_name}"')
                print(f"[POSTGRES AUTO-SETUP] Base de datos '{db_name}' creada automáticamente.")
        cur.close()
        conn.close()
    except Exception:
        pass



@contextmanager
def get_db_session():
    """
    Context manager seguro para transacciones en base de datos.
    Garantiza commit automático al finalizar y rollback + cierre en caso de excepción.
    """
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
