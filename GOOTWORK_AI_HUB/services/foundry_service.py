"""Servicio centralizado para invocar agentes existentes en Microsoft Foundry."""

from __future__ import annotations

import json
import os
from typing import Any, Callable

from azure.ai.projects import AIProjectClient
from dotenv import load_dotenv

from services.auth_service import get_credential
from services.security_service import sanitize_tool_output

AUTHORIZED_AGENT_KEYS = ("people", "support")


class FoundryConfigurationError(ValueError):
    """Error de configuración para la conexión con Microsoft Foundry."""


def _load_agent_registry() -> dict[str, str]:
    """Carga el mapa cerrado de identificadores lógicos a nombres de agentes."""
    load_dotenv()
    return {
        "people": os.getenv("AGENT_1_NAME", "GootWorkPeople").strip() or "GootWorkPeople",
        "support": os.getenv("AGENT_2_NAME", "GootWorkSupport").strip() or "GootWorkSupport",
    }


def _extract_response_text(response: Any) -> str:
    """Extrae el texto final de una respuesta de la Responses API de OpenAI."""
    output_text = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    chunks: list[str] = []
    for item in getattr(response, "output", []) or []:
        for content in getattr(item, "content", []) or []:
            text = getattr(content, "text", None)
            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())
    return "\n".join(chunks).strip()


class FoundryService:
    """Cliente reutilizable para consultar los agentes autorizados de Microsoft Foundry."""

    def __init__(self, endpoint: str | None = None, timeout: float = 45.0) -> None:
        load_dotenv()
        resolved_endpoint = (endpoint or os.getenv("FOUNDRY_PROJECT_ENDPOINT", "")).strip()
        if not resolved_endpoint:
            raise FoundryConfigurationError(
                "La variable de entorno FOUNDRY_PROJECT_ENDPOINT es obligatoria."
            )

        self.endpoint = resolved_endpoint
        self.timeout = timeout
        self._agent_registry = _load_agent_registry()
        self._credential = get_credential()
        self._project_client: AIProjectClient | None = None
        self._openai_client: Any = None

    @property
    def project_client(self) -> AIProjectClient:
        """Retorna la instancia reutilizable de AIProjectClient."""
        if self._project_client is None:
            self._project_client = AIProjectClient(
                endpoint=self.endpoint,
                credential=self._credential,
            )
        return self._project_client

    @property
    def openai_client(self) -> Any:
        """Retorna el cliente OpenAI autenticado contra el proyecto Foundry."""
        if self._openai_client is None:
            self._openai_client = self.project_client.get_openai_client()
        return self._openai_client

    def resolve_agent_name(self, agent_key: str) -> str:
        """Resuelve un identificador lógico autorizado al nombre real del agente."""
        normalized = agent_key.strip().lower()
        if normalized not in self._agent_registry:
            allowed = ", ".join(AUTHORIZED_AGENT_KEYS)
            raise ValueError(
                f"Identificador de agente no autorizado: '{agent_key}'. "
                f"Use uno de: {allowed}."
            )
        return self._agent_registry[normalized]

    def get_agent_metadata(self, agent_key: str) -> dict[str, str]:
        """Consulta los metadatos de un agente existente sin modificarlo."""
        agent_name = self.resolve_agent_name(agent_key)
        details = self.project_client.agents.get(agent_name=agent_name)
        return {
            "logical_key": agent_key.strip().lower(),
            "id": str(getattr(details, "id", "")),
            "name": str(getattr(details, "name", agent_name)),
        }

    def ask_agent(
        self,
        agent_key: str,
        prompt: str,
        *,
        previous_response_id: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_executor: Callable[[str, str], str] | None = None,
        max_tool_rounds: int = 5,
    ) -> dict[str, Any]:
        """Envía una consulta a un agente existente de Microsoft Foundry.

        Si ``previous_response_id`` se proporciona, encadena el contexto
        conversacional de forma nativa en la Responses API. Si ``tools`` y
        ``tool_executor`` se proporcionan, ejecuta el ciclo de Function Calling
        hasta obtener la respuesta textual final (limitado a ``max_tool_rounds``).
        """
        if not prompt or not prompt.strip():
            raise ValueError("La consulta no puede estar vacía.")

        agent_name = self.resolve_agent_name(agent_key)
        agent_ref = {
            "agent_reference": {
                "name": agent_name,
                "type": "agent_reference",
            }
        }

        request_kwargs: dict[str, Any] = {
            "input": prompt.strip(),
            "timeout": self.timeout,
            "extra_body": agent_ref,
        }
        if previous_response_id:
            request_kwargs["previous_response_id"] = previous_response_id

        response = self.openai_client.responses.create(**request_kwargs)
        used_dynamic_tools = False
        has_file_search = False
        effective_executor = tool_executor if agent_key.strip().lower() == "support" else None

        for _round in range(max_tool_rounds):
            output_items = getattr(response, "output", None) or []
            if any(getattr(item, "type", None) == "file_search_call" for item in output_items):
                has_file_search = True
            function_calls = [
                item for item in output_items if getattr(item, "type", None) == "function_call"
            ]
            if not function_calls or effective_executor is None:
                break

            used_dynamic_tools = True
            tool_outputs: list[dict[str, Any]] = []
            for call in function_calls:
                tool_name = str(getattr(call, "name", ""))
                call_id = str(getattr(call, "call_id", ""))
                raw_args = getattr(call, "arguments", "{}") or "{}"
                try:
                    tool_result = sanitize_tool_output(effective_executor(tool_name, raw_args))
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    tool_result = json.dumps(
                        {"ok": False, "error": f"No fue posible ejecutar la herramienta: {exc}"},
                        ensure_ascii=False,
                    )
                tool_outputs.append(
                    {
                        "type": "function_call_output",
                        "call_id": call_id,
                        "output": tool_result,
                    }
                )

            followup_kwargs: dict[str, Any] = {
                "input": tool_outputs,
                "previous_response_id": getattr(response, "id", None),
                "timeout": self.timeout,
                "extra_body": agent_ref,
            }
            response = self.openai_client.responses.create(**followup_kwargs)

        final_items = getattr(response, "output", None) or []
        if any(getattr(item, "type", None) == "file_search_call" for item in final_items):
            has_file_search = True

        answer = _extract_response_text(response)
        return {
            "logical_key": agent_key.strip().lower(),
            "agent_name": agent_name,
            "response_id": getattr(response, "id", None),
            "text": answer,
            "used_dynamic_tools": used_dynamic_tools,
            "has_file_search": has_file_search,
        }

    def close(self) -> None:
        """Cierra los clientes subyacentes si fueron inicializados."""
        if self._openai_client is not None:
            close_fn = getattr(self._openai_client, "close", None)
            if callable(close_fn):
                close_fn()
            self._openai_client = None

        if self._project_client is not None:
            self._project_client.close()
            self._project_client = None


_foundry_service_instance: FoundryService | None = None


def get_foundry_service() -> FoundryService:
    """Retorna la instancia singleton reutilizable de FoundryService."""
    global _foundry_service_instance
    if _foundry_service_instance is None:
        _foundry_service_instance = FoundryService()
    return _foundry_service_instance

