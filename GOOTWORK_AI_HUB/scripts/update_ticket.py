"""Script administrativo local para actualizar el estado de un ticket en SQLite."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.init_db import DEFAULT_DB_PATH
from services.ticket_service import ALLOWED_STATUSES


def _now_lima_iso() -> str:
    lima_tz = timezone(timedelta(hours=-5))
    return datetime.now(lima_tz).replace(microsecond=0).isoformat()


def update_ticket_record(
    ticket_id: str,
    status: str,
    resolution: str | None = None,
    *,
    db_path: Path | None = None,
) -> tuple[str, str]:
    """Actualiza estado y solución de un ticket existente mediante transacción segura."""
    normalized_id = ticket_id.strip().upper()
    if status not in ALLOWED_STATUSES:
        raise ValueError(
            f"Estado no permitido: '{status}'. Valores válidos: {', '.join(ALLOWED_STATUSES)}."
        )

    target_db = db_path or DEFAULT_DB_PATH
    if not target_db.exists():
        raise FileNotFoundError(f"No existe la base de datos: {target_db}")

    with sqlite3.connect(target_db) as conn:
        row = conn.execute(
            "SELECT status FROM tickets WHERE ticket_id = ?",
            (normalized_id,),
        ).fetchone()
        if row is None:
            raise LookupError(f"No existe el ticket '{normalized_id}'.")

        previous_status = str(row[0])
        updated_at = _now_lima_iso()
        if resolution is not None:
            conn.execute(
                """
                UPDATE tickets
                SET status = ?, resolution = ?, updated_at = ?
                WHERE ticket_id = ?
                """,
                (status, resolution.strip(), updated_at, normalized_id),
            )
        else:
            conn.execute(
                """
                UPDATE tickets
                SET status = ?, updated_at = ?
                WHERE ticket_id = ?
                """,
                (status, updated_at, normalized_id),
            )
        conn.commit()

    return previous_status, status


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Actualiza administrativamente un ticket de soporte en SQLite."
    )
    parser.add_argument("--ticket-id", required=True, help="Identificador del ticket (ej. TK-001)")
    parser.add_argument(
        "--status",
        required=True,
        choices=ALLOWED_STATUSES,
        help="Nuevo estado permitido del ticket",
    )
    parser.add_argument("--resolution", default=None, help="Texto descriptivo de resolución")
    args = parser.parse_args()

    try:
        prev_status, new_status = update_ticket_record(
            args.ticket_id,
            args.status,
            args.resolution,
        )
    except (ValueError, LookupError, FileNotFoundError, sqlite3.Error) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(
        f"[OK] Ticket {args.ticket_id.strip().upper()} actualizado: "
        f"estado anterior='{prev_status}' -> estado actual='{new_status}'."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

