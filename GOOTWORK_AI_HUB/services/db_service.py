"""Capa de acceso a datos unificada para SQLite (local) y PostgreSQL (producción)."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from dotenv import load_dotenv

DEFAULT_SQLITE_PATH = Path(__file__).resolve().parent.parent / "data" / "gootwork_support.db"
SUPPORTED_BACKENDS = ("sqlite", "postgresql")


class DatabaseConfigurationError(ValueError):
    """Error de configuración del motor de base de datos."""


class DatabaseUnavailableError(RuntimeError):
    """Error cuando la base de datos configurada no está disponible."""


def get_database_backend() -> str:
    """Retorna el motor configurado ('sqlite' o 'postgresql')."""
    load_dotenv()
    raw = os.getenv("DATABASE_BACKEND", "").strip().lower()
    if raw:
        if raw not in SUPPORTED_BACKENDS:
            raise DatabaseConfigurationError(
                f"DATABASE_BACKEND no soportado: '{raw}'. Use 'sqlite' o 'postgresql'."
            )
        return raw
    if os.getenv("DATABASE_URL", "").strip():
        return "postgresql"
    return "sqlite"


def get_database_url() -> str:
    """Retorna DATABASE_URL validada para PostgreSQL."""
    load_dotenv()
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise DatabaseConfigurationError(
            "La variable DATABASE_URL es obligatoria cuando DATABASE_BACKEND=postgresql."
        )
    return url


def _translate_sql(query: str, backend: str) -> str:
    """Convierte placeholders '?' a '%s' cuando el motor es PostgreSQL."""
    if backend == "postgresql":
        return query.replace("?", "%s")
    return query


@contextmanager
def get_connection(
    *,
    readonly: bool = False,
    db_path: Path | None = None,
) -> Iterator[tuple[Any, str]]:
    """Abre una conexión parametrizada al motor configurado ('sqlite' o 'postgresql')."""
    backend = "sqlite" if db_path is not None else get_database_backend()

    if backend == "sqlite":
        target = db_path or DEFAULT_SQLITE_PATH
        if readonly:
            if not target.exists() or not target.is_file():
                raise DatabaseUnavailableError(
                    "La base de datos de tickets no está disponible en este momento."
                )
            uri = f"file:{target.resolve().as_posix()}?mode=ro"
            try:
                conn = sqlite3.connect(uri, uri=True, timeout=5.0)
                conn.row_factory = sqlite3.Row
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(
                    "No fue posible abrir la base de datos SQLite en modo lectura."
                ) from exc
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                conn = sqlite3.connect(str(target), timeout=5.0)
                conn.row_factory = sqlite3.Row
            except sqlite3.Error as exc:
                raise DatabaseUnavailableError(
                    "No fue posible abrir la base de datos SQLite."
                ) from exc
        try:
            yield conn, "sqlite"
            if not readonly:
                conn.commit()
        except Exception:
            if not readonly:
                conn.rollback()
            raise
        finally:
            conn.close()
        return

    # PostgreSQL (Neon / externo)
    try:
        import psycopg  # type: ignore[import-not-found]
        from psycopg.rows import dict_row  # type: ignore[import-not-found]
    except ImportError as exc:
        raise DatabaseUnavailableError(
            "El driver 'psycopg' no está instalado para conectar a PostgreSQL."
        ) from exc

    url = get_database_url()
    try:
        conn = psycopg.connect(url, connect_timeout=10, row_factory=dict_row)
        if readonly:
            conn.execute("SET TRANSACTION READ ONLY")
    except Exception as exc:
        raise DatabaseUnavailableError(
            "No fue posible conectar con la base de datos PostgreSQL."
        ) from exc

    try:
        yield conn, "postgresql"
        if not readonly:
            conn.commit()
    except Exception:
        if not readonly:
            conn.rollback()
        raise
    finally:
        conn.close()


def execute_query(
    conn: Any,
    backend: str,
    query: str,
    params: tuple[Any, ...] = (),
) -> Any:
    """Ejecuta una consulta SQL parametrizada adaptada al motor."""
    sql = _translate_sql(query, backend)
    return conn.execute(sql, params)


def ensure_schema(*, db_path: Path | None = None) -> None:
    """Crea tablas e índices de forma idempotente y no destructiva."""
    with get_connection(readonly=False, db_path=db_path) as (conn, backend):
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
                status TEXT NOT NULL CHECK (
                    status IN ('Pendiente', 'En proceso', 'En espera', 'Resuelto', 'Cerrado', 'Reabierto')
                ),
                assigned_to TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                resolution TEXT
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets (status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets (priority)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets (category)")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                agent_key TEXT NOT NULL,
                session_id TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT 'Nueva conversación',
                user_name TEXT,
                last_response_id TEXT,
                rejection_count INTEGER NOT NULL DEFAULT 0,
                is_processing INTEGER NOT NULL DEFAULT 0,
                created_at DOUBLE PRECISION NOT NULL,
                updated_at DOUBLE PRECISION NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conv_session_agent ON conversations (session_id, agent_key)"
        )

        if backend == "postgresql":
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id SERIAL PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    response_time_ms INTEGER,
                    source_type TEXT,
                    tickets_json TEXT,
                    created_at DOUBLE PRECISION NOT NULL
                )
                """
            )
        else:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    response_time_ms INTEGER,
                    source_type TEXT,
                    tickets_json TEXT,
                    created_at DOUBLE PRECISION NOT NULL
                )
                """
            )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages (conversation_id, id)"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rate_limits (
                bucket_key TEXT PRIMARY KEY,
                window_start DOUBLE PRECISION NOT NULL,
                request_count INTEGER NOT NULL
            )
            """
        )
