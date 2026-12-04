"""Migración idempotente y no destructiva para SQLite (local) y PostgreSQL (producción)."""

from __future__ import annotations

import sys
from pathlib import Path

from scripts.init_db import INITIAL_TICKETS
from services.db_service import (
    ensure_schema,
    execute_query,
    get_connection,
    get_database_backend,
)


def migrate_database(*, db_path: Path | None = None) -> dict[str, int | str]:
    """Asegura el esquema y siembra los 20 tickets iniciales solo si la tabla está vacía."""
    backend = "sqlite" if db_path is not None else get_database_backend()
    ensure_schema(db_path=db_path)

    inserted = 0
    with get_connection(readonly=False, db_path=db_path) as (conn, active_backend):
        row = execute_query(conn, active_backend, "SELECT COUNT(*) AS total FROM tickets").fetchone()
        existing = int(row["total"]) if row else 0
        if existing == 0:
            for ticket in INITIAL_TICKETS:
                execute_query(
                    conn,
                    active_backend,
                    """
                    INSERT INTO tickets (
                        ticket_id, subject, description, category, priority,
                        status, assigned_to, created_at, updated_at, resolution
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    ticket,
                )
                inserted += 1
        final_row = execute_query(
            conn, active_backend, "SELECT COUNT(*) AS total FROM tickets"
        ).fetchone()
        total = int(final_row["total"]) if final_row else 0

    return {
        "backend": backend,
        "inserted_tickets": inserted,
        "total_tickets": total,
    }


def main() -> int:
    result = migrate_database()
    print(
        f"Migración completada (backend={result['backend']}, "
        f"tickets_insertados={result['inserted_tickets']}, "
        f"total_tickets={result['total_tickets']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
