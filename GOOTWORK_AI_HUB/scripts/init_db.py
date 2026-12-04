"""Inicialización idempotente de la base de datos SQLite de soporte técnico."""

from __future__ import annotations

import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "gootwork_support.db"
SCHEMA_PATH = BASE_DIR / "data" / "schema.sql"

INITIAL_TICKETS: list[tuple[str, str, str, str, str, str, str, str, str, str | None]] = [
    (
        "TK-001",
        "Error de acceso al sistema",
        "El colaborador no logra iniciar sesión en el portal interno tras cambio de área.",
        "Acceso y Cuentas",
        "P2",
        "Pendiente",
        "Ana Torres",
        "2026-11-20T09:15:00-05:00",
        "2026-11-20T09:15:00-05:00",
        None,
    ),
    (
        "TK-002",
        "Impresora no detectada",
        "La impresora de red del tercer piso no aparece disponible en la estación de trabajo.",
        "Hardware y Periféricos",
        "P3",
        "En proceso",
        "Luis Mendoza",
        "2026-11-20T10:30:00-05:00",
        "2026-11-21T11:00:00-05:00",
        None,
    ),
    (
        "TK-003",
        "Caída del portal web",
        "El portal web corporativo devuelve error 503 para múltiples áreas operativas.",
        "Aplicaciones Web",
        "P1",
        "En proceso",
        "Carlos Vega",
        "2026-11-21T08:05:00-05:00",
        "2026-11-21T08:20:00-05:00",
        None,
    ),
    (
        "TK-004",
        "Restablecimiento de contraseña",
        "Solicitud de restablecimiento de contraseña corporativa tras expiración periódica.",
        "Acceso y Cuentas",
        "P3",
        "Resuelto",
        "Ana Torres",
        "2026-11-21T09:40:00-05:00",
        "2026-11-21T10:15:00-05:00",
        "Se restableció la contraseña temporal mediante el flujo oficial de identidad.",
    ),
    (
        "TK-005",
        "Conexión Wi-Fi inestable",
        "Desconexiones intermitentes en la red inalámbrica corporativa del bloque B.",
        "Redes y Conectividad",
        "P2",
        "Pendiente",
        "Diego Quispe",
        "2026-11-21T14:10:00-05:00",
        "2026-11-21T14:10:00-05:00",
        None,
    ),
    (
        "TK-006",
        "Instalación de software",
        "Requerimiento de instalación de lector PDF corporativo autorizado.",
        "Software",
        "P4",
        "Cerrado",
        "Sofía Paredes",
        "2026-11-22T09:00:00-05:00",
        "2026-11-22T11:30:00-05:00",
        "Software instalado y validado conforme con el catálogo aprobado.",
    ),
    (
        "TK-007",
        "Correo no sincronizado",
        "El cliente de correo no descarga mensajes recientes desde la mañana.",
        "Aplicaciones Web",
        "P3",
        "En espera",
        "Ana Torres",
        "2026-11-22T10:20:00-05:00",
        "2026-11-22T12:00:00-05:00",
        None,
    ),
    (
        "TK-008",
        "Equipo con bajo rendimiento",
        "Lentitud severa al abrir hojas de cálculo y herramientas ofimáticas.",
        "Hardware y Periféricos",
        "P3",
        "En proceso",
        "Luis Mendoza",
        "2026-11-22T15:00:00-05:00",
        "2026-11-23T09:30:00-05:00",
        None,
    ),
    (
        "TK-009",
        "Error de permisos de usuario",
        "Acceso denegado a carpeta compartida de reportes mensuales.",
        "Acceso y Cuentas",
        "P2",
        "Pendiente",
        "Carlos Vega",
        "2026-11-23T08:45:00-05:00",
        "2026-11-23T08:45:00-05:00",
        None,
    ),
    (
        "TK-010",
        "Fallo del sistema de archivos",
        "Inconsistencia crítica detectada en volumen compartido de documentación.",
        "Infraestructura",
        "P1",
        "Resuelto",
        "Carlos Vega",
        "2026-11-23T09:10:00-05:00",
        "2026-11-23T13:45:00-05:00",
        "Volumen restaurado desde respaldo verificado y chequeo de integridad completado.",
    ),
    (
        "TK-011",
        "Actualización de aplicaciones",
        "Actualización programada de paquete ofimático en equipos de administración.",
        "Software",
        "P4",
        "Cerrado",
        "Sofía Paredes",
        "2026-11-23T14:00:00-05:00",
        "2026-11-23T16:20:00-05:00",
        "Actualización aplicada correctamente en los equipos asignados.",
    ),
    (
        "TK-012",
        "Pantalla sin imagen",
        "Monitor externo no recibe señal de video al conectar estación portátil.",
        "Hardware y Periféricos",
        "P3",
        "Pendiente",
        "Luis Mendoza",
        "2026-11-24T09:05:00-05:00",
        "2026-11-24T09:05:00-05:00",
        None,
    ),
    (
        "TK-013",
        "Error de conexión VPN",
        "Fallo al autenticar el túnel VPN corporativo desde trabajo remoto.",
        "Redes y Conectividad",
        "P2",
        "En proceso",
        "Diego Quispe",
        "2026-11-24T10:15:00-05:00",
        "2026-11-24T11:40:00-05:00",
        None,
    ),
    (
        "TK-014",
        "Bloqueo de cuenta",
        "Cuenta bloqueada tras múltiples intentos fallidos de inicio de sesión.",
        "Acceso y Cuentas",
        "P2",
        "Resuelto",
        "Ana Torres",
        "2026-11-24T11:50:00-05:00",
        "2026-11-24T12:15:00-05:00",
        "Cuenta desbloqueada tras validar identidad del colaborador.",
    ),
    (
        "TK-015",
        "Problemas de audio",
        "Micrófono de diadema no capta audio durante reuniones virtuales.",
        "Hardware y Periféricos",
        "P4",
        "En espera",
        "Luis Mendoza",
        "2026-11-25T08:30:00-05:00",
        "2026-11-25T09:10:00-05:00",
        None,
    ),
    (
        "TK-016",
        "Error de almacenamiento",
        "Alerta de espacio insuficiente en disco local de estación de diseño.",
        "Hardware y Periféricos",
        "P2",
        "Pendiente",
        "Sofía Paredes",
        "2026-11-25T10:00:00-05:00",
        "2026-11-25T10:00:00-05:00",
        None,
    ),
    (
        "TK-017",
        "Configuración de periféricos",
        "Configuración inicial de teclado y ratón inalámbricos para puesto nuevo.",
        "Hardware y Periféricos",
        "P4",
        "Cerrado",
        "Luis Mendoza",
        "2026-11-25T13:20:00-05:00",
        "2026-11-25T14:00:00-05:00",
        "Periféricos enlazados y probados en el puesto asignado.",
    ),
    (
        "TK-018",
        "Incidencia de seguridad",
        "Detección de correo de phishing dirigido al área de finanzas.",
        "Seguridad",
        "P1",
        "En proceso",
        "Diego Quispe",
        "2026-11-26T08:40:00-05:00",
        "2026-11-26T08:55:00-05:00",
        None,
    ),
    (
        "TK-019",
        "Aplicación no responde",
        "El módulo de facturación se congela al exportar reportes en PDF.",
        "Aplicaciones Web",
        "P3",
        "Reabierto",
        "Carlos Vega",
        "2026-11-26T11:00:00-05:00",
        "2026-11-26T15:30:00-05:00",
        None,
    ),
    (
        "TK-020",
        "Consulta de mantenimiento",
        "Solicitud de fecha de mantenimiento preventivo para equipos de contabilidad.",
        "Mantenimiento",
        "P4",
        "Resuelto",
        "Sofía Paredes",
        "2026-11-26T16:00:00-05:00",
        "2026-11-26T16:45:00-05:00",
        "Mantenimiento preventivo programado según calendario mensual del área.",
    ),
]


def init_database(db_path: Path | None = None) -> int:
    """Inicializa el esquema y los 20 tickets iniciales de forma idempotente."""
    target_db = db_path or DEFAULT_DB_PATH
    target_db.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    with sqlite3.connect(target_db) as conn:
        conn.executescript(schema_sql)
        before_count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        conn.executemany(
            """
            INSERT OR IGNORE INTO tickets (
                ticket_id, subject, description, category, priority,
                status, assigned_to, created_at, updated_at, resolution
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            INITIAL_TICKETS,
        )
        conn.commit()
        after_count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]

    return after_count - before_count


def main() -> int:
    inserted = init_database()
    with sqlite3.connect(DEFAULT_DB_PATH) as conn:
        total = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    print(
        f"[OK] Base de datos inicializada en {DEFAULT_DB_PATH} "
        f"(nuevos={inserted}, total={total})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

