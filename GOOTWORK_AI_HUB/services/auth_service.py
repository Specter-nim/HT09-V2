"""Servicio centralizado de autenticación con Microsoft Entra ID (local y producción)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Callable

from azure.core.credentials import TokenCredential
from azure.identity import (
    ClientSecretCredential,
    DeviceCodeCredential,
    InteractiveBrowserCredential,
)
from dotenv import load_dotenv

FOUNDRY_SCOPE = "https://ai.azure.com/.default"
SUPPORTED_LOCAL_METHODS = ("interactive_browser", "device_code")
SUPPORTED_AUTH_METHODS = ("interactive_browser", "device_code", "client_secret")
SUPPORTED_AUTH_MODES = ("local", "production")

_credential_instance: TokenCredential | None = None
_credential_cache_key: tuple[str, str, str] | None = None


class AuthConfigurationError(ValueError):
    """Error de configuración en las variables de autenticación."""


def _default_device_code_prompt(
    verification_uri: str,
    user_code: str,
    expires_on: datetime,
) -> None:
    """Muestra las instrucciones de inicio de sesión para DeviceCodeCredential."""
    print(
        "\n[Autenticación Device Code] "
        f"Abra {verification_uri} e ingrese el código: {user_code} "
        f"(expira: {expires_on.isoformat()})\n",
        flush=True,
    )


def get_tenant_id() -> str:
    """Obtiene el Tenant ID de Microsoft Entra ID desde la variable de entorno."""
    load_dotenv()
    tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
    if not tenant_id:
        raise AuthConfigurationError(
            "La variable de entorno AZURE_TENANT_ID es obligatoria y no está definida."
        )
    return tenant_id


def is_production_environment() -> bool:
    """Determina si la aplicación se ejecuta en modo producción / serverless."""
    load_dotenv()
    mode = os.getenv("AZURE_AUTH_MODE", "").strip().lower()
    if mode == "production":
        return True
    if mode == "local":
        return False
    return bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))


def get_auth_mode() -> str:
    """Retorna 'production' o 'local' según el entorno configurado."""
    return "production" if is_production_environment() else "local"


def get_auth_method() -> str:
    """Obtiene y valida el método de autenticación según el modo (local o producción)."""
    load_dotenv()
    mode = get_auth_mode()
    raw_method = os.getenv("AZURE_AUTH_METHOD", "").strip().lower()

    if mode == "production":
        if raw_method and raw_method != "client_secret":
            raise AuthConfigurationError(
                "En modo producción solo está permitido ClientSecretCredential "
                "(AZURE_AUTH_METHOD=client_secret); no se permite DeviceCodeCredential."
            )
        return "client_secret"

    method = raw_method or "interactive_browser"
    if method not in SUPPORTED_AUTH_METHODS:
        raise AuthConfigurationError(
            f"Método de autenticación no soportado: '{method}'. "
            f"Valores permitidos: {', '.join(SUPPORTED_AUTH_METHODS)}."
        )
    return method


def get_credential(
    *,
    force_refresh: bool = False,
    device_code_callback: Callable[[str, str, datetime], None] | None = None,
) -> TokenCredential:
    """Retorna una instancia reutilizable de credencial de Microsoft Entra ID.

    - Desarrollo local: ``InteractiveBrowserCredential`` o ``DeviceCodeCredential``.
    - Producción (Vercel): ``ClientSecretCredential`` sin fallback interactivo.
    """
    global _credential_instance, _credential_cache_key

    load_dotenv()
    tenant_id = get_tenant_id()
    auth_mode = get_auth_mode()
    auth_method = get_auth_method()
    client_id = os.getenv("AZURE_CLIENT_ID", "").strip()
    cache_key = (tenant_id, auth_mode, f"{auth_method}:{client_id}")

    if (
        not force_refresh
        and _credential_instance is not None
        and _credential_cache_key == cache_key
    ):
        return _credential_instance

    if auth_method == "client_secret":
        client_secret = os.getenv("AZURE_CLIENT_SECRET", "").strip()
        if not client_id or not client_secret:
            raise AuthConfigurationError(
                "Faltan AZURE_CLIENT_ID y/o AZURE_CLIENT_SECRET para autenticar "
                "en producción mediante ClientSecretCredential."
            )
        credential: TokenCredential = ClientSecretCredential(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
        )
    elif auth_method == "interactive_browser":
        credential = InteractiveBrowserCredential(tenant_id=tenant_id)
    else:
        callback = device_code_callback or _default_device_code_prompt
        credential = DeviceCodeCredential(
            tenant_id=tenant_id,
            prompt_callback=callback,
        )

    _credential_instance = credential
    _credential_cache_key = cache_key
    return _credential_instance


def verify_token_acquisition(scope: str = FOUNDRY_SCOPE) -> dict[str, Any]:
    """Solicita un token para el scope indicado sin exponer su valor."""
    credential = get_credential()
    access_token = credential.get_token(scope)
    expires_at = datetime.fromtimestamp(access_token.expires_on, tz=timezone.utc)
    return {
        "authenticated": bool(access_token.token),
        "auth_mode": get_auth_mode(),
        "auth_method": get_auth_method(),
        "tenant_id": get_tenant_id(),
        "scope": scope,
        "expires_at_utc": expires_at.isoformat(),
    }
