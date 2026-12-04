"""Ejecutor seguro de herramientas de solo lectura para GootWorkSupport."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.ticket_service import (
    ALLOWED_PRIORITIES,
    ALLOWED_STATUSES,
    TicketDatabaseUnavailableError,
    TicketValidationError,
    get_ticket,
    get_ticket_statistics,
    list_tickets,
)

AUTHORIZED_SUPPORT_TOOLS = frozenset(
    {"get_ticket", "list_tickets", "get_ticket_statistics"}
)

SUPPORT_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "get_ticket",
        "description": (
            "Consulta la información actualizada de una incidencia de soporte técnico "
            "mediante su identificador único."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "ticket_id": {
                    "type": "string",
                    "description": "Identificador único del ticket en formato TK-001.",
                }
            },
            "required": ["ticket_id"],
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "list_tickets",
        "description": (
            "Lista incidencias registradas aplicando filtros opcionales por estado, "
            "prioridad y categoría."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": list(ALLOWED_STATUSES),
                    "description": "Filtro opcional por estado del ticket.",
                },
                "priority": {
                    "type": "string",
                    "enum": list(ALLOWED_PRIORITIES),
                    "description": "Filtro opcional por prioridad (P1, P2, P3, P4).",
                },
                "category": {
                    "type": "string",
                    "description": "Filtro opcional por categoría de la incidencia.",
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "description": "Cantidad máxima de registros a devolver (máximo 20).",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "type": "function",
        "name": "get_ticket_statistics",
        "description": (
            "Obtiene cantidades y estadísticas actualizadas de las incidencias registradas."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": list(ALLOWED_STATUSES),
                    "description": "Filtro opcional por estado.",
                },
                "priority": {
                    "type": "string",
                    "enum": list(ALLOWED_PRIORITIES),
                    "description": "Filtro opcional por prioridad.",
                },
                "category": {
                    "type": "string",
                    "description": "Filtro opcional por categoría.",
                },
            },
            "additionalProperties": False,
        },
    },
]


class UnauthorizedToolError(PermissionError):
    """Error lanzado cuando se intenta invocar una herramienta no autorizada."""


def execute_support_tool(
    agent_key: str,
    tool_name: str,
    arguments_json: str,
    *,
    db_path: Path | None = None,
) -> str:
    """Valida y ejecuta únicamente herramientas de lectura autorizadas para Support."""
    if agent_key != "support":
        raise UnauthorizedToolError(
            "Solo el agente GootWorkSupport está autorizado para consultar tickets."
        )

    if tool_name not in AUTHORIZED_SUPPORT_TOOLS:
        raise UnauthorizedToolError(
            f"La función '{tool_name}' no está en la lista cerrada de herramientas autorizadas."
        )

    try:
        args = json.loads(arguments_json) if arguments_json else {}
    except json.JSONDecodeError:
        return json.dumps(
            {"ok": False, "error": "Argumentos JSON inválidos para la herramienta."},
            ensure_ascii=False,
        )

    if not isinstance(args, dict):
        return json.dumps(
            {"ok": False, "error": "Los argumentos de la herramienta deben ser un objeto JSON."},
            ensure_ascii=False,
        )

    try:
        if tool_name == "get_ticket":
            result = get_ticket(args.get("ticket_id", ""), db_path=db_path)
        elif tool_name == "list_tickets":
            limit = args.get("limit", 20)
            result = list_tickets(
                status=args.get("status"),
                priority=args.get("priority"),
                category=args.get("category"),
                limit=limit if limit is not None else 20,
                db_path=db_path,
            )
        else:
            result = get_ticket_statistics(
                status=args.get("status"),
                priority=args.get("priority"),
                category=args.get("category"),
                db_path=db_path,
            )
        return json.dumps({"ok": True, "data": result}, ensure_ascii=False)
    except TicketValidationError as exc:
        return json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
    except TicketDatabaseUnavailableError as exc:
        return json.dumps(
            {
                "ok": False,
                "error": str(exc),
                "unavailable": True,
            },
            ensure_ascii=False,
        )


PUBLIC_TICKET_FIELDS = (
    "ticket_id",
    "subject",
    "status",
    "priority",
    "category",
    "assigned_to",
    "updated_at",
)


def extract_public_tickets_from_tool_output(
    tool_name: str, tool_output_json: str
) -> list[dict[str, Any]]:
    """Extrae únicamente campos públicos permitidos desde el resultado real de SQLite."""
    if tool_name not in ("get_ticket", "list_tickets"):
        return []
    try:
        parsed = json.loads(tool_output_json)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, dict) or not parsed.get("ok"):
        return []

    data = parsed.get("data")
    if not isinstance(data, dict):
        return []

    raw_items: list[dict[str, Any]] = []
    if tool_name == "get_ticket" and data.get("found") and isinstance(data.get("ticket"), dict):
        raw_items = [data["ticket"]]
    elif tool_name == "list_tickets" and isinstance(data.get("tickets"), list):
        raw_items = [t for t in data["tickets"] if isinstance(t, dict)]

    return [
        {field: item.get(field) for field in PUBLIC_TICKET_FIELDS if field in item}
        for item in raw_items
    ]

