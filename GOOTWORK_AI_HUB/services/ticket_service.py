"""Servicio de solo lectura parametrizado para consultar tickets en SQLite."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from services.db_service import (
    DEFAULT_SQLITE_PATH,
    DatabaseUnavailableError,
    execute_query,
    get_connection,
)

DEFAULT_DB_PATH = DEFAULT_SQLITE_PATH

ALLOWED_PRIORITIES = ("P1", "P2", "P3", "P4")
ALLOWED_STATUSES = (
    "Pendiente",
    "En proceso",
    "En espera",
    "Resuelto",
    "Cerrado",
    "Reabierto",
)
TICKET_ID_PATTERN = re.compile(r"^TK-\d{3,6}$")


class TicketValidationError(ValueError):
    """Error de validación en parámetros de consulta de tickets."""


class TicketDatabaseUnavailableError(RuntimeError):
    """Error cuando la base de datos SQLite no está disponible o legible."""


def _connect_readonly(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DEFAULT_DB_PATH
    if not target.exists() or not target.is_file():
        raise TicketDatabaseUnavailableError(
            "La base de datos de tickets no está disponible en este momento."
        )
    try:
        uri = f"file:{target.resolve().as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error as exc:
        raise TicketDatabaseUnavailableError(
            "No fue posible abrir la base de datos de tickets en modo lectura."
        ) from exc


def _row_to_dict(row: Any) -> dict[str, Any]:
    return {
        "ticket_id": row["ticket_id"],
        "subject": row["subject"],
        "description": row["description"],
        "category": row["category"],
        "priority": row["priority"],
        "status": row["status"],
        "assigned_to": row["assigned_to"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "resolution": row["resolution"],
    }


def _validate_filters(
    status: str | None,
    priority: str | None,
    category: str | None,
) -> tuple[str | None, str | None, str | None]:
    clean_status: str | None = None
    if status is not None and str(status).strip():
        candidate = str(status).strip()
        if candidate not in ALLOWED_STATUSES:
            raise TicketValidationError(
                f"Estado inválido. Valores permitidos: {', '.join(ALLOWED_STATUSES)}."
            )
        clean_status = candidate

    clean_priority: str | None = None
    if priority is not None and str(priority).strip():
        candidate = str(priority).strip().upper()
        if candidate not in ALLOWED_PRIORITIES:
            raise TicketValidationError(
                f"Prioridad inválida. Valores permitidos: {', '.join(ALLOWED_PRIORITIES)}."
            )
        clean_priority = candidate

    clean_category: str | None = None
    if category is not None and str(category).strip():
        candidate = str(category).strip()
        if len(candidate) > 60:
            raise TicketValidationError("La categoría supera la longitud máxima permitida.")
        clean_category = candidate

    return clean_status, clean_priority, clean_category


def get_ticket(ticket_id: str, *, db_path: Path | None = None) -> dict[str, Any]:
    """Obtiene un ticket por su identificador único (formato TK-001)."""
    if not isinstance(ticket_id, str) or not ticket_id.strip():
        raise TicketValidationError("El identificador 'ticket_id' es obligatorio.")
    normalized_id = ticket_id.strip().upper()
    if not TICKET_ID_PATTERN.match(normalized_id):
        raise TicketValidationError("Formato de 'ticket_id' inválido (esperado: TK-001).")

    try:
        with get_connection(readonly=True, db_path=db_path) as (conn, backend):
            row = execute_query(
                conn,
                backend,
                """
                SELECT ticket_id, subject, description, category, priority,
                       status, assigned_to, created_at, updated_at, resolution
                FROM tickets
                WHERE ticket_id = ?
                """,
                (normalized_id,),
            ).fetchone()
    except DatabaseUnavailableError as exc:
        raise TicketDatabaseUnavailableError(str(exc)) from exc
    except Exception as exc:
        raise TicketDatabaseUnavailableError(
            "Error al consultar el registro de incidencias."
        ) from exc

    if row is None:
        return {
            "found": False,
            "ticket_id": normalized_id,
            "message": f"No se encontró ningún ticket con el identificador {normalized_id}.",
        }
    return {
        "found": True,
        "ticket": _row_to_dict(row),
    }


def list_tickets(
    status: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    limit: int = 20,
    *,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Lista tickets aplicando filtros opcionales y un límite máximo de 20."""
    clean_status, clean_priority, clean_category = _validate_filters(
        status, priority, category
    )
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 or limit > 20:
        raise TicketValidationError("El parámetro 'limit' debe ser un entero entre 1 y 20.")

    clauses: list[str] = []
    params: list[Any] = []
    if clean_status is not None:
        clauses.append("status = ?")
        params.append(clean_status)
    if clean_priority is not None:
        clauses.append("priority = ?")
        params.append(clean_priority)
    if clean_category is not None:
        clauses.append("LOWER(category) = LOWER(?)")
        params.append(clean_category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        "SELECT ticket_id, subject, description, category, priority, "
        "status, assigned_to, created_at, updated_at, resolution "
        f"FROM tickets {where_sql} ORDER BY ticket_id ASC LIMIT ?"
    )
    params.append(limit)

    try:
        with get_connection(readonly=True, db_path=db_path) as (conn, backend):
            rows = execute_query(conn, backend, query, tuple(params)).fetchall()
    except DatabaseUnavailableError as exc:
        raise TicketDatabaseUnavailableError(str(exc)) from exc
    except Exception as exc:
        raise TicketDatabaseUnavailableError(
            "Error al listar las incidencias registradas."
        ) from exc

    return {
        "count": len(rows),
        "limit": limit,
        "tickets": [_row_to_dict(row) for row in rows],
    }


def get_ticket_statistics(
    status: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    *,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Obtiene cantidades y desglose estadístico de tickets con filtros opcionales."""
    clean_status, clean_priority, clean_category = _validate_filters(
        status, priority, category
    )

    clauses: list[str] = []
    params: list[Any] = []
    if clean_status is not None:
        clauses.append("status = ?")
        params.append(clean_status)
    if clean_priority is not None:
        clauses.append("priority = ?")
        params.append(clean_priority)
    if clean_category is not None:
        clauses.append("LOWER(category) = LOWER(?)")
        params.append(clean_category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    try:
        with get_connection(readonly=True, db_path=db_path) as (conn, backend):
            total_row = execute_query(
                conn,
                backend,
                f"SELECT COUNT(*) AS total FROM tickets {where_sql}",
                tuple(params),
            ).fetchone()
            total = total_row["total"] if total_row else 0
            by_status = {
                row["status"]: row["cnt"]
                for row in execute_query(
                    conn,
                    backend,
                    f"SELECT status, COUNT(*) AS cnt FROM tickets {where_sql} GROUP BY status",
                    tuple(params),
                ).fetchall()
            }
            by_priority = {
                row["priority"]: row["cnt"]
                for row in execute_query(
                    conn,
                    backend,
                    f"SELECT priority, COUNT(*) AS cnt FROM tickets {where_sql} GROUP BY priority",
                    tuple(params),
                ).fetchall()
            }
            by_category = {
                row["category"]: row["cnt"]
                for row in execute_query(
                    conn,
                    backend,
                    f"SELECT category, COUNT(*) AS cnt FROM tickets {where_sql} GROUP BY category",
                    tuple(params),
                ).fetchall()
            }
    except DatabaseUnavailableError as exc:
        raise TicketDatabaseUnavailableError(str(exc)) from exc
    except Exception as exc:
        raise TicketDatabaseUnavailableError(
            "Error al calcular las estadísticas de incidencias."
        ) from exc

    return {
        "total": total,
        "filters": {
            "status": clean_status,
            "priority": clean_priority,
            "category": clean_category,
        },
        "by_status": by_status,
        "by_priority": by_priority,
        "by_category": by_category,
    }

