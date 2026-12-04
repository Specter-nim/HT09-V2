"""Backend Flask para GootWork AI Hub (prototipo académico local)."""

from __future__ import annotations

import hmac
import logging
import os
import secrets
import sys
import time
from typing import Any

from azure.core.exceptions import (
    ClientAuthenticationError,
    HttpResponseError,
    ServiceRequestError,
)
from azure.identity import CredentialUnavailableError
from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
)
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from services.auth_service import (
    AuthConfigurationError,
    is_production_environment,
    verify_token_acquisition,
)
from services.db_service import DatabaseConfigurationError, DatabaseUnavailableError
from services.conversation_service import (
    ConversationBusyError,
    ConversationNotFoundError,
    ConversationOwnershipError,
    ConversationService,
    get_conversation_service,
)
from services.foundry_service import (
    AUTHORIZED_AGENT_KEYS,
    FoundryConfigurationError,
    FoundryService,
    get_foundry_service,
)
from services.security_service import (
    classify_user_request,
    extract_safe_user_name,
    validate_agent_output,
)
from services.tool_service import (
    execute_support_tool,
    extract_public_tickets_from_tool_output,
)

APP_VERSION = "1.0.0"
MAX_MESSAGE_LENGTH = 4000
MAX_HTTP_BODY_BYTES = 16 * 1024  # 16 KB

AGENT_CATALOG: list[dict[str, str]] = [
    {
        "id": "people",
        "name": "GootWork People",
        "area": "Recursos Humanos",
        "description": "Asistente especializado en consultas laborales y administrativas.",
        "slogan": "Tu bienestar laboral, nuestra prioridad",
    },
    {
        "id": "support",
        "name": "GootWork Support",
        "area": "Soporte Técnico y Atención al Cliente",
        "description": "Asistente especializado en incidencias y servicios tecnológicos.",
        "slogan": "Soluciones inteligentes, soporte eficiente",
    },
]

logger = logging.getLogger("gootwork_ai_hub")


def _configure_logging() -> None:
    """Configura el registro técnico sin exponer secretos ni mensajes de usuario."""
    if logger.handlers:
        return
    handler = logging.StreamHandler(stream=sys.stdout)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def _error_response(status_code: int, code: str, message: str):
    """Construye una respuesta JSON de error consistente."""
    return (
        jsonify(
            {
                "success": False,
                "error": {
                    "code": code,
                    "message": message,
                },
            }
        ),
        status_code,
    )


def _classify_foundry_exception(exc: Exception) -> tuple[int, str, str, str]:
    """Mapea excepciones internas a (status_code, error_code, public_message, category)."""
    if isinstance(
        exc,
        (
            AuthConfigurationError,
            FoundryConfigurationError,
            DatabaseConfigurationError,
            DatabaseUnavailableError,
        ),
    ):
        return (
            503,
            "SERVICE_UNAVAILABLE",
            "El servicio no está configurado o disponible temporalmente para procesar consultas.",
            "configuration",
        )
    if isinstance(exc, (ClientAuthenticationError, CredentialUnavailableError, AuthenticationError)):
        return (
            503,
            "AUTH_UNAVAILABLE",
            "La autenticación con el servicio de IA no está disponible en este momento.",
            "authentication",
        )
    if isinstance(exc, PermissionDeniedError):
        return (
            503,
            "AUTHORIZATION_ERROR",
            "No se cuenta con autorización para acceder al agente solicitado.",
            "authorization",
        )
    if isinstance(exc, RateLimitError):
        return (
            429,
            "RATE_LIMIT_EXCEEDED",
            "Se alcanzó el límite de solicitudes o cuota del servicio. Intenta nuevamente más tarde.",
            "rate_limit",
        )
    if isinstance(exc, (APITimeoutError, TimeoutError)):
        return (
            504,
            "GATEWAY_TIMEOUT",
            "El agente tardó demasiado en responder. Intenta nuevamente.",
            "timeout",
        )
    if isinstance(exc, HttpResponseError):
        status = getattr(exc, "status_code", None)
        if status in (401, 403):
            return (
                503,
                "AUTHORIZATION_ERROR",
                "No se cuenta con autorización para acceder al servicio de Foundry.",
                "authorization",
            )
        if status == 429:
            return (
                429,
                "RATE_LIMIT_EXCEEDED",
                "Se alcanzó el límite de solicitudes del servicio. Intenta nuevamente más tarde.",
                "rate_limit",
            )
        if status in (408, 504):
            return (
                504,
                "GATEWAY_TIMEOUT",
                "El servicio de Foundry excedió el tiempo de espera.",
                "timeout",
            )
        return (
            502,
            "FOUNDRY_BAD_GATEWAY",
            "Error de comunicación con Microsoft Foundry.",
            "foundry_http",
        )
    if isinstance(exc, APIStatusError):
        status = getattr(exc, "status_code", None)
        if status == 429:
            return (
                429,
                "RATE_LIMIT_EXCEEDED",
                "Se alcanzó el límite de solicitudes del servicio. Intenta nuevamente más tarde.",
                "rate_limit",
            )
        if status in (408, 504):
            return (
                504,
                "GATEWAY_TIMEOUT",
                "El servicio de Foundry excedió el tiempo de espera.",
                "timeout",
            )
        return (
            502,
            "FOUNDRY_BAD_GATEWAY",
            "Error de comunicación con Microsoft Foundry.",
            "foundry_api",
        )
    if isinstance(exc, (ServiceRequestError, APIConnectionError, ConnectionError)):
        return (
            502,
            "FOUNDRY_CONNECTION_ERROR",
            "No fue posible establecer conexión con Microsoft Foundry.",
            "connectivity",
        )
    return (
        500,
        "INTERNAL_SERVER_ERROR",
        "Ocurrió un error interno inesperado al procesar la solicitud.",
        "internal_error",
    )


SESSION_COOKIE_NAME = "gootwork_sid"
DEMO_AUTH_COOKIE_NAME = "gootwork_demo_auth"
_RUNTIME_SECRET_KEY = secrets.token_hex(32)


def _get_signing_secret() -> str:
    load_dotenv()
    configured = os.getenv("FLASK_SECRET_KEY", "").strip()
    if configured:
        return configured
    if is_production_environment() and _get_demo_access_code():
        raise AuthConfigurationError(
            "FLASK_SECRET_KEY es obligatoria en producción cuando DEMO_ACCESS_CODE está activo."
        )
    return _RUNTIME_SECRET_KEY


def _get_demo_access_code() -> str:
    load_dotenv()
    return os.getenv("DEMO_ACCESS_CODE", "").strip() if is_production_environment() else ""


def _is_demo_authenticated() -> bool:
    expected = _get_demo_access_code()
    if not expected:
        return True
    token = request.cookies.get(DEMO_AUTH_COOKIE_NAME, "").strip()
    if not token:
        return False
    serializer = URLSafeTimedSerializer(_get_signing_secret(), salt="gootwork-demo-auth")
    try:
        data = serializer.loads(token, max_age=86400)
        return isinstance(data, dict) and data.get("authorized") is True
    except (BadSignature, SignatureExpired):
        return False


def _resolve_session_id() -> tuple[str, str | None]:
    """Obtiene el identificador de sesión aislado (cookie HttpOnly + pestaña opcional)."""
    cookie_sid = request.cookies.get(SESSION_COOKIE_NAME, "").strip()
    new_cookie_sid: str | None = None
    if not cookie_sid:
        cookie_sid = secrets.token_urlsafe(18)
        new_cookie_sid = cookie_sid

    tab_id = request.headers.get("X-Session-ID", "").strip()[:64]
    effective_sid = f"{cookie_sid}:{tab_id}" if tab_id else cookie_sid
    return effective_sid, new_cookie_sid


def create_app(
    foundry_service: FoundryService | Any | None = None,
    conversation_service: ConversationService | None = None,
) -> Flask:
    """Crea y configura la aplicación Flask sin iniciar autenticación automática."""
    _configure_logging()

    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_HTTP_BODY_BYTES
    app.config["JSON_SORT_KEYS"] = False
    conv_manager = conversation_service if conversation_service is not None else ConversationService()

    @app.before_request
    def _track_request_start() -> None:
        g.request_start_time = time.monotonic()
        g.agent_id = "-"
        g.error_category = None
        session_id, new_cookie_sid = _resolve_session_id()
        g.session_id = session_id
        g.new_cookie_sid = new_cookie_sid

    @app.after_request
    def _log_request_summary(response):
        is_https = request.is_secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https"
        secure_cookie = is_production_environment() and is_https
        new_cookie_sid = getattr(g, "new_cookie_sid", None)
        if new_cookie_sid:
            response.set_cookie(
                SESSION_COOKIE_NAME,
                new_cookie_sid,
                httponly=True,
                secure=secure_cookie,
                samesite="Lax",
                path="/",
            )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; img-src 'self' data:; connect-src 'self'"
        )
        elapsed_ms = int((time.monotonic() - getattr(g, "request_start_time", time.monotonic())) * 1000)
        error_category = getattr(g, "error_category", None)
        extra_error = f" error_category={error_category}" if error_category else ""
        logger.info(
            "method=%s path=%s agent=%s status=%s duration_ms=%s%s",
            request.method,
            request.path,
            getattr(g, "agent_id", "-"),
            response.status_code,
            elapsed_ms,
            extra_error,
        )
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def _handle_payload_too_large(_exc):
        g.error_category = "payload_too_large"
        return _error_response(
            413,
            "PAYLOAD_TOO_LARGE",
            "El tamaño de la solicitud excede el límite permitido.",
        )

    @app.errorhandler(404)
    def _handle_not_found(_exc):
        g.error_category = "not_found"
        return _error_response(404, "NOT_FOUND", "El recurso solicitado no existe.")

    @app.errorhandler(405)
    def _handle_method_not_allowed(_exc):
        g.error_category = "method_not_allowed"
        return _error_response(
            405,
            "METHOD_NOT_ALLOWED",
            "El método HTTP no está permitido para este endpoint.",
        )

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "GootWork AI Hub",
                "version": APP_VERSION,
            }
        )

    @app.get("/api/agents")
    def list_agents():
        return jsonify({"agents": AGENT_CATALOG})

    @app.get("/api/auth/status")
    def auth_status():
        required = bool(_get_demo_access_code())
        return jsonify(
            {
                "demo_auth_required": required,
                "authenticated": _is_demo_authenticated(),
            }
        )

    @app.post("/api/auth/demo")
    def demo_login():
        expected = _get_demo_access_code()
        if not expected:
            return jsonify({"success": True, "authenticated": True})
        payload = request.get_json(silent=True) or {}
        candidate = str(payload.get("code", "")).strip()
        if not candidate or not hmac.compare_digest(candidate, expected):
            g.error_category = "demo_auth_failed"
            return _error_response(401, "INVALID_ACCESS_CODE", "Código de acceso inválido.")
        serializer = URLSafeTimedSerializer(_get_signing_secret(), salt="gootwork-demo-auth")
        token = serializer.dumps({"authorized": True})
        resp = jsonify({"success": True, "authenticated": True})
        is_https = request.is_secure or request.headers.get("X-Forwarded-Proto", "").lower() == "https"
        resp.set_cookie(
            DEMO_AUTH_COOKIE_NAME,
            token,
            httponly=True,
            secure=is_production_environment() and is_https,
            samesite="Lax",
            max_age=86400,
            path="/",
        )
        return resp

    @app.post("/api/auth/logout")
    def demo_logout():
        resp = jsonify({"success": True, "authenticated": False})
        resp.delete_cookie(DEMO_AUTH_COOKIE_NAME, path="/")
        return resp

    @app.post("/api/chat")
    def chat():
        if not _is_demo_authenticated():
            g.error_category = "demo_auth_required"
            return _error_response(
                401,
                "DEMO_AUTH_REQUIRED",
                "Se requiere ingresar el código de acceso para usar el asistente.",
            )
        if not request.is_json:
            g.error_category = "unsupported_media_type"
            return _error_response(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                "La solicitud debe enviarse con Content-Type application/json.",
            )

        try:
            payload = request.get_json(silent=False)
        except BadRequest:
            g.error_category = "invalid_json"
            return _error_response(
                400,
                "INVALID_JSON",
                "El cuerpo de la solicitud no contiene JSON válido.",
            )

        if not isinstance(payload, dict):
            g.error_category = "invalid_payload"
            return _error_response(
                400,
                "INVALID_PAYLOAD",
                "El cuerpo JSON debe ser un objeto.",
            )

        if "agent" not in payload or not isinstance(payload["agent"], str):
            g.error_category = "invalid_agent"
            return _error_response(
                400,
                "INVALID_AGENT",
                "El campo 'agent' es obligatorio y debe ser una cadena de texto.",
            )

        agent_id = payload["agent"].strip().lower()
        if agent_id not in AUTHORIZED_AGENT_KEYS:
            g.error_category = "invalid_agent"
            return _error_response(
                400,
                "INVALID_AGENT",
                "El agente seleccionado no está disponible.",
            )
        g.agent_id = agent_id

        if "message" not in payload:
            g.error_category = "missing_message"
            return _error_response(
                400,
                "MISSING_MESSAGE",
                "El campo 'message' es obligatorio.",
            )

        raw_message = payload["message"]
        if not isinstance(raw_message, str):
            g.error_category = "invalid_message_type"
            return _error_response(
                400,
                "INVALID_MESSAGE_TYPE",
                "El campo 'message' debe ser una cadena de texto.",
            )

        cleaned_message = raw_message.strip()
        if not cleaned_message:
            g.error_category = "empty_message"
            return _error_response(
                400,
                "EMPTY_MESSAGE",
                "El mensaje no puede estar vacío.",
            )

        if len(cleaned_message) > MAX_MESSAGE_LENGTH:
            g.error_category = "message_too_long"
            return _error_response(
                400,
                "MESSAGE_TOO_LONG",
                f"El mensaje excede el máximo permitido de {MAX_MESSAGE_LENGTH} caracteres.",
            )

        raw_conv_id = payload.get("conversation_id")
        if raw_conv_id is not None and not isinstance(raw_conv_id, str):
            g.error_category = "invalid_conversation"
            return _error_response(
                400,
                "INVALID_CONVERSATION",
                "El campo 'conversation_id' debe ser una cadena o null.",
            )

        session_id = getattr(g, "session_id", "default")
        allowed_rate, _remaining = conv_manager.check_rate_limit(
            f"chat:{session_id}", max_requests=30, window_seconds=60
        )
        if not allowed_rate:
            g.error_category = "rate_limit"
            return _error_response(
                429,
                "RATE_LIMIT_EXCEEDED",
                "Demasiadas solicitudes en un corto periodo. Intenta nuevamente en unos segundos.",
            )
        requested_conv_id = raw_conv_id.strip() if isinstance(raw_conv_id, str) else ""

        if requested_conv_id:
            try:
                conv_record = conv_manager.get_conversation(
                    requested_conv_id, agent_id, session_id
                )
            except (ConversationNotFoundError, ConversationOwnershipError):
                g.error_category = "invalid_conversation"
                return _error_response(
                    404,
                    "INVALID_CONVERSATION",
                    "La conversación indicada no existe o no pertenece a este agente y sesión.",
                )
        else:
            conv_record = conv_manager.create_conversation(agent_id, session_id)

        try:
            conv_manager.acquire_processing(conv_record)
        except ConversationBusyError:
            g.error_category = "conversation_busy"
            return _error_response(
                409,
                "CONVERSATION_BUSY",
                "Ya existe una solicitud en proceso para esta conversación.",
            )

        start = time.monotonic()
        classification = classify_user_request(
            agent_id,
            cleaned_message,
            recent_messages=conv_record.recent_user_messages,
            rejection_count=conv_record.rejection_count,
        )
        if not classification.allow_agent:
            conv_manager.release_processing(
                conv_record,
                user_message=None,
                increment_rejection=True,
            )
            conv_manager.append_message(conv_record.conversation_id, "user", cleaned_message)
            conv_manager.append_message(
                conv_record.conversation_id,
                "assistant",
                str(classification.safe_reply),
                response_time_ms=int((time.monotonic() - start) * 1000),
            )
            elapsed_ms = int((time.monotonic() - start) * 1000)
            logger.info(
                "scope_blocked agent=%s category=%s reason=%s",
                agent_id,
                classification.category,
                classification.rejection_reason,
            )
            return jsonify(
                {
                    "success": True,
                    "agent": agent_id,
                    "conversation_id": conv_record.conversation_id,
                    "reply": classification.safe_reply,
                    "response_time_ms": elapsed_ms,
                    "scope_blocked": True,
                    "scope_category": classification.category,
                }
            )

        detected_name = extract_safe_user_name(cleaned_message)
        new_response_id: str | None = None
        collected_tickets: dict[str, dict[str, Any]] = {}
        result: dict[str, Any] = {}
        try:
            service = foundry_service if foundry_service is not None else get_foundry_service()
            ask_kwargs: dict[str, Any] = {}
            if conv_record.last_response_id:
                ask_kwargs["previous_response_id"] = conv_record.last_response_id
            if agent_id == "support" and isinstance(service, FoundryService):
                def _support_tool_executor(name: str, args: str) -> str:
                    tool_out = execute_support_tool("support", name, args)
                    for ticket in extract_public_tickets_from_tool_output(name, tool_out):
                        tid = ticket.get("ticket_id")
                        if isinstance(tid, str) and tid:
                            collected_tickets[tid] = ticket
                    return tool_out

                ask_kwargs["tool_executor"] = _support_tool_executor

            result = service.ask_agent(agent_id, cleaned_message, **ask_kwargs)

            raw_reply = (result.get("text") or "").strip()
            if not raw_reply:
                g.error_category = "empty_agent_response"
                return _error_response(
                    502,
                    "EMPTY_AGENT_RESPONSE",
                    "El agente no devolvió una respuesta textual válida.",
                )
            output_check = validate_agent_output(
                agent_id,
                raw_reply,
                rejection_count=conv_record.rejection_count,
            )
            if not output_check.valid:
                logger.warning(
                    "output_validation_blocked agent=%s violations=%s",
                    agent_id,
                    ",".join(output_check.violations),
                )
            reply = output_check.sanitized_reply
            new_response_id = result.get("response_id")
        except Exception as exc:  # pylint: disable=broad-exception-caught
            status_code, error_code, public_msg, category = _classify_foundry_exception(exc)
            g.error_category = category
            return _error_response(status_code, error_code, public_msg)
        finally:
            conv_manager.release_processing(
                conv_record,
                last_response_id=new_response_id,
                user_name=detected_name,
                user_message=cleaned_message,
                ticket_ids=list(collected_tickets.keys()),
            )

        elapsed_ms = int((time.monotonic() - start) * 1000)
        tickets_list = list(collected_tickets.values()) if collected_tickets else None
        source_type = (
            "tickets_db"
            if result.get("used_dynamic_tools")
            else ("knowledge_base" if result.get("has_file_search") else None)
        )
        conv_manager.append_message(conv_record.conversation_id, "user", cleaned_message)
        conv_manager.append_message(
            conv_record.conversation_id,
            "assistant",
            reply,
            response_time_ms=elapsed_ms,
            source_type=source_type,
            tickets=tickets_list,
        )
        response_payload: dict[str, Any] = {
            "success": True,
            "agent": agent_id,
            "conversation_id": conv_record.conversation_id,
            "reply": reply,
            "response_time_ms": elapsed_ms,
        }
        if source_type:
            response_payload["source_type"] = source_type
        if tickets_list:
            response_payload["tickets"] = tickets_list
        return jsonify(response_payload)

    @app.get("/api/conversations")
    def list_conversations_endpoint():
        if not _is_demo_authenticated():
            return _error_response(
                401,
                "DEMO_AUTH_REQUIRED",
                "Se requiere ingresar el código de acceso para consultar el historial.",
            )
        session_id = getattr(g, "session_id", "default")
        conversations = conv_manager.list_session_conversations(session_id)
        return jsonify({"success": True, "conversations": conversations})

    @app.patch("/api/conversations/<string:conversation_id>")
    def rename_conversation_endpoint(conversation_id: str):
        if not _is_demo_authenticated():
            return _error_response(
                401,
                "DEMO_AUTH_REQUIRED",
                "Se requiere ingresar el código de acceso.",
            )
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title", "")).strip()
        if not title:
            return _error_response(400, "INVALID_TITLE", "El título no puede estar vacío.")
        session_id = getattr(g, "session_id", "default")
        renamed = conv_manager.rename_conversation(conversation_id, session_id, title)
        if not renamed:
            return _error_response(
                404,
                "INVALID_CONVERSATION",
                "La conversación no existe en la sesión actual.",
            )
        return jsonify({"success": True, "conversation_id": conversation_id, "title": title[:80]})

    @app.delete("/api/conversations/<string:conversation_id>")
    def delete_conversation_endpoint(conversation_id: str):
        if not _is_demo_authenticated():
            return _error_response(401, "DEMO_AUTH_REQUIRED", "Se requiere código de acceso.")
        session_id = getattr(g, "session_id", "default")
        deleted = conv_manager.delete_conversation(conversation_id, session_id)
        if not deleted:
            g.error_category = "conversation_not_found"
            return _error_response(
                404,
                "INVALID_CONVERSATION",
                "La conversación no existe en la sesión actual.",
            )
        return jsonify({"success": True, "deleted": True, "conversation_id": conversation_id})

    @app.delete("/api/conversations")
    def clear_conversations_endpoint():
        if not _is_demo_authenticated():
            return _error_response(401, "DEMO_AUTH_REQUIRED", "Se requiere código de acceso.")
        session_id = getattr(g, "session_id", "default")
        cleared_count = conv_manager.clear_session(session_id)
        return jsonify({"success": True, "cleared_count": cleared_count})

    return app


# Instancia WSGI compatible con Vercel serverless
app = create_app()


def main() -> int:
    """Autentica una única vez e inicia el servidor Flask local en 127.0.0.1:5000."""
    _configure_logging()
    logger.info("Iniciando GootWork AI Hub Backend v%s...", APP_VERSION)
    print(
        "=== GootWork AI Hub | Inicializando autenticación Microsoft Entra ID ===",
        flush=True,
    )
    print(
        "Si se solicita inicio de sesión manual (Device Code), complételo en su "
        "navegador para habilitar el servidor.",
        flush=True,
    )

    service: FoundryService | None = None
    try:
        token_info = verify_token_acquisition()
        logger.info(
            "Autenticación inicial completada (método=%s, expira=%s).",
            token_info["auth_method"],
            token_info["expires_at_utc"],
        )
        service = get_foundry_service()
        # Inicializa el cliente de proyecto y OpenAI una sola vez para reutilizarlos.
        _ = service.openai_client
    except Exception as exc:  # pylint: disable=broad-exception-caught
        _, error_code, public_msg, category = _classify_foundry_exception(exc)
        logger.error(
            "No fue posible inicializar la autenticación/conexión (%s - %s).",
            category,
            error_code,
        )
        print(f"[ERROR DE INICIO] {public_msg}", flush=True)
        return 1

    app = create_app(foundry_service=service)
    logger.info("Servidor Flask listo en http://127.0.0.1:5000 (debug=False, reloader=False)")
    print("Servidor disponible en http://127.0.0.1:5000", flush=True)
    try:
        app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
    finally:
        logger.info("Cerrando servidor GootWork AI Hub Backend...")
        if service is not None:
            service.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

