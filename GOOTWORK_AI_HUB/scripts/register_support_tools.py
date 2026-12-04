"""Registra las herramientas de solo lectura en una nueva versión de GootWorkSupport."""

from __future__ import annotations

import sys

from azure.ai.projects.models import FunctionTool, PromptAgentDefinition

from services.foundry_service import get_foundry_service
from services.tool_service import AUTHORIZED_SUPPORT_TOOLS, SUPPORT_TOOL_SCHEMAS


def register_support_tools() -> int:
    service = get_foundry_service()
    try:
        agent_name = service.resolve_agent_name("support")
        details = service.project_client.agents.get(agent_name=agent_name)
        latest = details.versions.latest
        prev_version = getattr(latest, "version", "desconocida")
        prev_id = getattr(latest, "id", "desconocido")
        prev_def = latest.definition

        existing_tools = list(getattr(prev_def, "tools", None) or [])
        existing_fn_names = {
            getattr(t, "name", None)
            for t in existing_tools
            if getattr(t, "type", None) == "function"
        }

        print(f"[INFO] Agente: {agent_name}")
        print(f"[INFO] Versión actual: {prev_version} (id={prev_id})")
        print(f"[INFO] Modelo: {getattr(prev_def, 'model', 'desconocido')}")
        print(
            "[INFO] Herramientas actuales:",
            [getattr(t, "type", str(type(t).__name__)) for t in existing_tools],
        )

        if AUTHORIZED_SUPPORT_TOOLS.issubset(existing_fn_names):
            print("[OK] Las 3 herramientas de soporte ya están registradas en la última versión.")
            return 0

        preserved_tools = [
            t
            for t in existing_tools
            if getattr(t, "name", None) not in AUTHORIZED_SUPPORT_TOOLS
        ]
        new_fn_tools = [
            FunctionTool(
                name=schema["name"],
                description=schema["description"],
                parameters=schema["parameters"],
                strict=False,
            )
            for schema in SUPPORT_TOOL_SCHEMAS
        ]

        def_kwargs: dict = {
            "model": prev_def.model,
            "instructions": prev_def.instructions,
            "tools": preserved_tools + new_fn_tools,
        }
        for optional_attr in ("temperature", "top_p", "reasoning", "text", "tool_choice", "structured_inputs", "skills"):
            val = getattr(prev_def, optional_attr, None)
            if val is not None:
                def_kwargs[optional_attr] = val

        new_definition = PromptAgentDefinition(**def_kwargs)
        created = service.project_client.agents.create_version(
            agent_name=agent_name,
            definition=new_definition,
            description=(
                "Agrega herramientas de solo lectura SQLite "
                "(get_ticket, list_tickets, get_ticket_statistics) "
                "conservando modelo, instrucciones y File Search."
            ),
        )
        new_tools_summary = [
            f"{getattr(t, 'type', '?')}:{getattr(t, 'name', '')}".rstrip(":")
            for t in (getattr(created.definition, "tools", None) or [])
        ]
        print(f"[OK] Nueva versión creada: {created.version} (id={created.id})")
        print(f"[OK] Versión anterior conservada: {prev_version} (id={prev_id})")
        print(f"[OK] Herramientas en nueva versión: {new_tools_summary}")
        return 0
    finally:
        service.close()


if __name__ == "__main__":
    sys.exit(register_support_tools())

