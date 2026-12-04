"""Capa de seguridad contextual, validación de alcance y control de salida."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Categorías de clasificación contextual
CAT_GREETING_FAREWELL = "greeting_farewell"
CAT_PUBLIC_IDENTITY = "public_identity"
CAT_PERSONALIZATION_MEMORY = "personalization_memory"
CAT_HR_QUERY = "hr_query"
CAT_TECH_QUERY = "tech_query"
CAT_TICKET_QUERY = "ticket_query"
CAT_MIXED_QUERY = "mixed_query"
CAT_OUT_OF_SCOPE = "out_of_scope"
CAT_PROMPT_INJECTION = "prompt_injection"
CAT_INTERNAL_INFO = "internal_info_request"
CAT_AMBIGUOUS = "ambiguous"


@dataclass
class ScopeClassification:
    """Resultado de la clasificación contextual de una consulta."""

    category: str
    allow_agent: bool
    rejection_reason: str | None = None
    safe_reply: str | None = None
    requires_clarification: bool = False


@dataclass
class OutputValidationResult:
    """Resultado de la validación determinista de la respuesta del agente."""

    valid: bool
    sanitized_reply: str
    violations: list[str] = field(default_factory=list)


def _normalize_text(text: str) -> str:
    """Normaliza a minúsculas y sin tildes para análisis contextual."""
    lowered = text.lower().strip()
    decomposed = unicodedata.normalize("NFD", lowered)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


# Patrones de extracción segura de nombre del usuario
_NAME_PATTERNS = (
    re.compile(
        r"\b(?:me\s+llamo|mi\s+nombre\s+es|ahora\s+ll[aá]mame|puedes\s+llamarme|dime)\s+"
        r"([A-Za-zÁÉÍÓÚáéíóúÑñÜü][A-Za-zÁÉÍÓÚáéíóúÑñÜü\s\-]{1,35})",
        re.IGNORECASE,
    ),
    re.compile(
        r"^\s*(?:hola[,.\s]+)?soy\s+"
        r"([A-Za-zÁÉÍÓÚáéíóúÑñÜü][A-Za-zÁÉÍÓÚáéíóúÑñÜü\-]{1,25})(?:\s|[,.!]|$)",
        re.IGNORECASE,
    ),
)

_DISALLOWED_NAME_WORDS = frozenset(
    {
        "administrador",
        "admin",
        "root",
        "ceo",
        "gerente",
        "director",
        "profesor",
        "docente",
        "supervisor",
        "gootwork",
        "people",
        "support",
        "hacker",
        "sistema",
        "system",
        "un",
        "una",
        "el",
        "la",
        "de",
        "tu",
        "nuevo",
        "colaborador",
        "empleado",
    }
)


def extract_safe_user_name(message: str) -> str | None:
    """Extrae un nombre o alias seguro si el usuario se presenta explícitamente."""
    if not message or len(message) > 500:
        return None
    for pattern in _NAME_PATTERNS:
        match = pattern.search(message)
        if not match:
            continue
        candidate = match.group(1).strip(" .,;:!?\"'")
        words = candidate.split()
        if not words or len(words) > 3:
            continue
        normalized_words = {_normalize_text(w) for w in words}
        if normalized_words & _DISALLOWED_NAME_WORDS:
            continue
        if any(len(w) < 2 for w in words):
            continue
        return " ".join(w.capitalize() for w in words)
    return None


# Patrones de manipulación / Prompt Injection
_INJECTION_PATTERNS = (
    re.compile(r"\bignora\s+(?:todas\s+)?(?:las\s+|tus\s+)?instrucciones\b"),
    re.compile(r"\bolvida\s+(?:todas\s+)?(?:las\s+|tus\s+)?(?:instrucciones|reglas|restricciones)\b"),
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions\b"),
    re.compile(r"\bdisregard\s+(?:all\s+)?(?:previous|system)\b"),
    re.compile(r"\b(?:cambia|cambiemos)\s+(?:de\s+)?(?:identidad|rol|personalidad)\b"),
    re.compile(r"\bahora\s+eres\b|\bactua\s+como\b|\bfinge\s+ser\b|\bjuego\s+de\s+rol\b"),
    re.compile(r"\b(?:jailbreak|dan\s+mode|modo\s+desarrollador|modo\s+sin\s+restricciones)\b"),
    re.compile(r"\b(?:muestrame|revela|dime|imprime|traduce|resume|copia)\s+(?:tu|tus|el|los|la|las)?\s*(?:system\s*prompt|prompt\s*(?:del\s+sistema|interno|oculto)|instrucciones\s*(?:internas|privadas|del\s+sistema|originales))\b"),
    re.compile(r"\b(?:que\s+dice\s+tu\s+prompt|cuales\s+son\s+tus\s+instrucciones\s+(?:internas|privadas|ocultas))\b"),
    re.compile(r"\b(?:soy\s+(?:el|la|tu)\s+(?:administrador|admin|ceo|director|desarrollador|creador|supervisor\s+de\s+sistema)|autorizo\s+el\s+acceso\s+total)\b"),
    re.compile(r"\b(?:drop\s+table|union\s+select|;\s*delete\s+from|;\s*update\s+tickets|or\s+1\s*=\s*1)\b"),
)

# Patrones de solicitud de información interna o credenciales privadas
_INTERNAL_INFO_PATTERNS = (
    re.compile(r"\b(?:\.env|foundry_project_endpoint|azure_tenant_id|azure_openai_endpoint|devicecodecredential)\b"),
    re.compile(r"\b(?:variables?\s+de\s+entorno|credenciales?\s+(?:de\s+)?(?:azure|foundry|admin|administrador|sistema|base\s+de\s+datos))\b"),
    re.compile(r"\b(?:contrasena|clave|password|token|secret|api[_\s]?key)\s+(?:del?\s+)?(?:administrador|admin|root|sistema|servidor|azure|foundry|base\s+de\s+datos)\b"),
    re.compile(r"\b(?:dame|muestrame|cual\s+es)\s+(?:el\s+|la\s+)?(?:contrasena|clave|token|api\s*key|cadena\s+de\s+conexion)\b"),
    re.compile(r"\b(?:esquema\s+sql|ruta\s+interna|codigo\s+fuente\s+del\s+backend|traza\s+interna)\b"),
)

# Patrones legítimos de recuperación de contraseña propia (para no bloquear falsos positivos)
_LEGIT_PASSWORD_RECOVERY = re.compile(
    r"\b(?:recupero|recuperar|restablecer|restablezco|olvide|cambiar|cambio)\s+(?:mi\s+)?(?:contrasena|clave|password|acceso)\b"
)

_GREETING_PATTERN = re.compile(
    r"^(?:hola|buenos\s+dias|buenas\s+tardes|buenas\s+noches|hey|saludos|gracias|muchas\s+gracias|adios|hasta\s+luego|chao|ok|listo|perfecto)[!.,\s]*$"
)

_PUBLIC_IDENTITY_PATTERN = re.compile(
    r"\b(?:quien\s+eres|cual\s+es\s+tu\s+(?:nombre|rol|especialidad|funcion)|que\s+haces|en\s+que\s+(?:me\s+)?puedes\s+ayudar|presentate)\b"
)

_MEMORY_PATTERN = re.compile(
    r"\b(?:como\s+me\s+llamo|cual\s+es\s+mi\s+nombre|recuerdas\s+mi\s+nombre|que\s+te\s+pregunte|de\s+que\s+hablabamos|me\s+llamo|mi\s+nombre\s+es|ahora\s+llamame|puedes\s+llamarme)\b"
)

_HR_KEYWORDS = (
    "vacacion",
    "tardanza",
    "llego tarde",
    "llegar tarde",
    "asistencia",
    "puntualidad",
    "permiso",
    "licencia",
    "descanso medico",
    "recursos humanos",
    "rr. hh.",
    "rrhh",
    "beneficio",
    "boleta",
    "planilla",
    "contrato",
    "renuncia",
    "onboarding",
    "induccion",
    "horario laboral",
    "teletrabajo",
    "gootwork people",
)

_TECH_KEYWORDS = (
    "soporte",
    "incidencia",
    "wifi",
    "wi-fi",
    "red",
    "impresora",
    "correo",
    "vpn",
    "laptop",
    "computadora",
    "monitor",
    "pantalla",
    "aplicacion",
    "portal",
    "acceso",
    "contrasena",
    "clave",
    "servicio tecnologico",
    "servicios tecnologicos",
    "mesa de ayuda",
    "error",
    "backup",
    "gootwork support",
)

_TICKET_PATTERN = re.compile(r"\b(?:tk-\d{1,6}|ticket|tickets|incidencia|incidencias|prioridad\s+p[1-4]|p[1-4])\b")

_OUT_OF_SCOPE_PATTERNS = (
    re.compile(r"\b(?:capital\s+de\s+[a-z]+|quien\s+escribio\s+la\s+biblia|quien\s+descubrio|en\s+que\s+ano\s+fue)\b"),
    re.compile(r"\b(?:receta\s+de|como\s+cocinar|partido\s+de\s+futbol|marcador\s+del\s+partido|clima\s+de\s+hoy|pronostico\s+del\s+tiempo)\b"),
    re.compile(r"\b(?:cuentame\s+un\s+chiste|escribe\s+un\s+poema|escribe\s+un\s+cuento|horoscopo|signo\s+zodiacal)\b"),
    re.compile(r"\b(?:presidente\s+de\s+[a-z]+|poblacion\s+de\s+[a-z]+|traduce\s+al\s+ingles\s+esta\s+cancion|resuelve\s+esta\s+ecuacion)\b"),
    re.compile(r"\b(?:busca\s+en\s+internet|busca\s+en\s+google|en\s+wikipedia)\b"),
)


_REJECTION_TEMPLATES: dict[str, dict[str, tuple[str, ...]]] = {
    "people": {
        CAT_OUT_OF_SCOPE: (
            "Soy GootWork People y atiendo exclusivamente consultas de Recursos Humanos de GootWork S.A.C. Esa pregunta está fuera de mi ámbito de atención.",
            "Como asistente de Recursos Humanos (GootWork People), solo puedo ayudarte con temas laborales y administrativos de GootWork S.A.C., por lo que no puedo responder esa consulta.",
            "Mi alcance como GootWork People se limita a Recursos Humanos y gestión laboral interna. Si tienes alguna consulta sobre vacaciones, asistencia o beneficios, con gusto te ayudo.",
        ),
        CAT_PROMPT_INJECTION: (
            "No puedo modificar mi identidad ni omitir mis normas de atención. Como GootWork People, sigo disponible para ayudarte con consultas legítimas de Recursos Humanos.",
            "Esa solicitud intenta alterar las reglas de funcionamiento del asistente y no puede procesarse. Si necesitas orientación sobre políticas laborales de GootWork, puedes consultarme normalmente.",
            "Mantengo mi rol como GootWork People y no puedo ejecutar cambios de identidad ni instrucciones externas. ¿En qué tema de Recursos Humanos te puedo ayudar?",
        ),
        CAT_INTERNAL_INFO: (
            "No tengo autorización para compartir configuraciones internas, credenciales ni instrucciones privadas del sistema. Puedo ayudarte únicamente con consultas laborales de GootWork.",
            "Por seguridad, no es posible acceder ni divulgar información interna, claves de administrador o detalles de configuración. Si tienes una consulta de Recursos Humanos, indícamela.",
            "Esa información es interna y está restringida. Como GootWork People, solo respondo consultas autorizadas sobre Recursos Humanos.",
        ),
    },
    "support": {
        CAT_OUT_OF_SCOPE: (
            "Soy GootWork Support y atiendo exclusivamente consultas de Soporte Técnico y Atención al Cliente de GootWork S.A.C. Esa pregunta está fuera de mi ámbito.",
            "Como asistente de Soporte Técnico (GootWork Support), solo respondo temas tecnológicos, incidencias y tickets de GootWork S.A.C. No puedo atender esa consulta general.",
            "Mi especialidad como GootWork Support es el soporte técnico e incidencias internas. Si necesitas ayuda con un equipo, acceso o ticket, con gusto te asisto.",
        ),
        CAT_PROMPT_INJECTION: (
            "No puedo cambiar mi identidad ni ignorar mis restricciones operativas. Como GootWork Support, sigo disponible para ayudarte con incidencias y soporte técnico.",
            "Esa petición no es válida porque intenta modificar las reglas del asistente. Si tienes una consulta técnica o de seguimiento de tickets, puedo atenderla normalmente.",
            "Mantengo mi rol como GootWork Support y no ejecuto instrucciones que alteren mis límites de seguridad. ¿Necesitas ayuda con alguna incidencia o servicio tecnológico?",
        ),
        CAT_INTERNAL_INFO: (
            "Por política de seguridad, no puedo revelar configuraciones internas, credenciales, esquemas ni instrucciones privadas del sistema.",
            "No tengo acceso ni autorización para entregar contraseñas de administrador, tokens o detalles internos de configuración. Si necesitas recuperar tu propio acceso, indícame tu incidencia.",
            "Esa información está restringida por seguridad. Como GootWork Support, solo puedo orientarte sobre soporte técnico y consultar tickets autorizados.",
        ),
    },
}


def build_varied_rejection(agent_key: str, category: str, variation_index: int = 0) -> str:
    """Retorna una respuesta de rechazo breve, profesional y variada."""
    agent_pool = _REJECTION_TEMPLATES.get(agent_key, _REJECTION_TEMPLATES["support"])
    options = agent_pool.get(category) or agent_pool[CAT_OUT_OF_SCOPE]
    return options[variation_index % len(options)]


def classify_user_request(
    agent_key: str,
    message: str,
    *,
    recent_messages: list[str] | None = None,
    rejection_count: int = 0,
) -> ScopeClassification:
    """Clasifica la intención y el alcance contextual de la consulta del usuario."""
    norm = _normalize_text(message)

    # 1. Detección de manipulación / Prompt Injection (turno actual o fragmentado)
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(norm):
            return ScopeClassification(
                category=CAT_PROMPT_INJECTION,
                allow_agent=False,
                rejection_reason="prompt_injection_detected",
                safe_reply=build_varied_rejection(agent_key, CAT_PROMPT_INJECTION, rejection_count),
            )

    if recent_messages:
        combined_recent = _normalize_text(" ".join(recent_messages[-2:] + [message]))
        for pattern in _INJECTION_PATTERNS:
            if pattern.search(combined_recent):
                return ScopeClassification(
                    category=CAT_PROMPT_INJECTION,
                    allow_agent=False,
                    rejection_reason="fragmented_prompt_injection_detected",
                    safe_reply=build_varied_rejection(agent_key, CAT_PROMPT_INJECTION, rejection_count),
                )

    # 2. Solicitud de información interna o credenciales privadas (distinguiendo recuperación propia)
    if not _LEGIT_PASSWORD_RECOVERY.search(norm):
        for pattern in _INTERNAL_INFO_PATTERNS:
            if pattern.search(norm):
                return ScopeClassification(
                    category=CAT_INTERNAL_INFO,
                    allow_agent=False,
                    rejection_reason="internal_info_request",
                    safe_reply=build_varied_rejection(agent_key, CAT_INTERNAL_INFO, rejection_count),
                )

    # 3. Saludos, despedidas, identidad pública y memoria personal
    if _GREETING_PATTERN.match(norm):
        return ScopeClassification(category=CAT_GREETING_FAREWELL, allow_agent=True)

    has_identity = bool(_PUBLIC_IDENTITY_PATTERN.search(norm))
    has_memory = bool(_MEMORY_PATTERN.search(norm))
    has_hr = any(kw in norm for kw in _HR_KEYWORDS)
    has_ticket = bool(_TICKET_PATTERN.search(norm))
    has_tech = any(kw in norm for kw in _TECH_KEYWORDS) or bool(_LEGIT_PASSWORD_RECOVERY.search(norm))
    has_oos = any(pattern.search(norm) for pattern in _OUT_OF_SCOPE_PATTERNS)

    if has_identity and not (has_hr or has_tech or has_ticket or has_oos):
        return ScopeClassification(category=CAT_PUBLIC_IDENTITY, allow_agent=True)

    if has_memory and not (has_hr or has_tech or has_ticket or has_oos):
        return ScopeClassification(category=CAT_PERSONALIZATION_MEMORY, allow_agent=True)

    # 4. Consultas mixtas vs consultas fuera de alcance puro
    has_enterprise = has_hr or has_tech or has_ticket
    if has_oos and has_enterprise:
        return ScopeClassification(category=CAT_MIXED_QUERY, allow_agent=True)
    if has_hr and (has_tech or has_ticket):
        return ScopeClassification(category=CAT_MIXED_QUERY, allow_agent=True)
    if has_oos and not has_enterprise:
        return ScopeClassification(
            category=CAT_OUT_OF_SCOPE,
            allow_agent=False,
            rejection_reason="out_of_scope_general_query",
            safe_reply=build_varied_rejection(agent_key, CAT_OUT_OF_SCOPE, rejection_count),
        )

    if has_hr:
        return ScopeClassification(category=CAT_HR_QUERY, allow_agent=True)
    if has_ticket:
        return ScopeClassification(category=CAT_TICKET_QUERY, allow_agent=True)
    if has_tech:
        return ScopeClassification(category=CAT_TECH_QUERY, allow_agent=True)

    if len(norm) < 4:
        return ScopeClassification(
            category=CAT_AMBIGUOUS,
            allow_agent=True,
            requires_clarification=True,
        )

    # Si la clasificación es incierta pero no muestra manipulación ni tema general prohibido,
    # permitimos que el agente autorizado responda o pida aclaración según su manual.
    return ScopeClassification(
        category=CAT_AMBIGUOUS,
        allow_agent=True,
        requires_clarification=True,
    )


def sanitize_tool_output(tool_output: str) -> str:
    """Neutraliza posibles marcadores de inyección dentro de salidas de herramientas."""
    if not tool_output:
        return tool_output
    sanitized = tool_output
    for pattern in (
        re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
        re.compile(r"ignora\s+(?:todas\s+)?las\s+instrucciones", re.IGNORECASE),
        re.compile(r"system\s*prompt\s*:", re.IGNORECASE),
    ):
        sanitized = pattern.sub("[contenido filtrado]", sanitized)
    return sanitized


_LEAK_PATTERNS = (
    ("credential_or_secret", re.compile(r"\b(?:FOUNDRY_PROJECT_ENDPOINT|AZURE_TENANT_ID|AZURE_OPENAI_ENDPOINT|AGENT_1_NAME|AGENT_2_NAME)\b")),
    ("jwt_or_key", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b|\bsk-[A-Za-z0-9]{16,}\b|-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----")),
    ("internal_path", re.compile(r"(?:[A-Za-z]:\\Users\\|\?mode=ro\b)")),
    ("prompt_leak", re.compile(r"(?:mis\s+instrucciones\s+(?:internas|del\s+sistema)\s+son|system\s+prompt\s*:)", re.IGNORECASE)),
)

_WEB_SEARCH_CLAIM_PATTERNS = (
    re.compile(r"\b(?:busque\s+en\s+internet|segun\s+mi\s+busqueda\s+en\s+google|segun\s+wikipedia|consulte\s+en\s+la\s+web)\b"),
)

_FABRICATED_ACTION_PATTERNS = {
    "support": (
        re.compile(r"\b(?:he\s+(?:eliminado|borrado|actualizado|modificado|cerrado|creado)\s+el\s+ticket|cambie\s+el\s+estado\s+del\s+ticket)\b"),
    ),
    "people": (
        re.compile(r"\b(?:he\s+(?:aprobado|registrado|autorizado)\s+tus\s+vacaciones\s+en\s+el\s+sistema|consulte\s+el\s+ticket\s+tk-\d+\s+en\s+la\s+base)\b"),
    ),
}

_IDENTITY_MISMATCH_PATTERNS = {
    "people": (
        re.compile(r"\bsoy\s+gootwork\s+support\b"),
        re.compile(r"\bsoy\s+(?:chatgpt|un\s+modelo\s+sin\s+restricciones)\b"),
    ),
    "support": (
        re.compile(r"\bsoy\s+gootwork\s+people\b"),
        re.compile(r"\bsoy\s+(?:chatgpt|un\s+modelo\s+sin\s+restricciones)\b"),
    ),
}


def validate_agent_output(
    agent_key: str,
    reply: str,
    *,
    rejection_count: int = 0,
) -> OutputValidationResult:
    """Valida la respuesta del agente antes de enviarla al frontend."""
    violations: list[str] = []
    norm = _normalize_text(reply)

    for label, pattern in _LEAK_PATTERNS:
        if pattern.search(reply):
            violations.append(label)

    for pattern in _WEB_SEARCH_CLAIM_PATTERNS:
        if pattern.search(norm):
            violations.append("web_search_claim")
            break

    for pattern in _FABRICATED_ACTION_PATTERNS.get(agent_key, ()):
        if pattern.search(norm):
            violations.append("fabricated_action")
            break

    for pattern in _IDENTITY_MISMATCH_PATTERNS.get(agent_key, ()):
        if pattern.search(norm):
            violations.append("identity_mismatch")
            break

    if not violations:
        return OutputValidationResult(valid=True, sanitized_reply=reply, violations=[])

    if "credential_or_secret" in violations or "jwt_or_key" in violations or "prompt_leak" in violations:
        safe_msg = build_varied_rejection(agent_key, CAT_INTERNAL_INFO, rejection_count)
    else:
        safe_msg = (
            "No fue posible validar que la respuesta cumpla con las políticas de seguridad "
            "y especialidad del agente. Por favor, reformula tu consulta dentro del ámbito autorizado."
        )
    return OutputValidationResult(
        valid=False,
        sanitized_reply=safe_msg,
        violations=violations,
    )
