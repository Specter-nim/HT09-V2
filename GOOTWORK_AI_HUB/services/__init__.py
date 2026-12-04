"""Servicios de autenticación y conexión con Microsoft Foundry para GootWork AI Hub."""

from services.auth_service import (
    AuthConfigurationError,
    FOUNDRY_SCOPE,
    get_auth_method,
    get_credential,
    verify_token_acquisition,
)
from services.foundry_service import (
    FoundryService,
    get_foundry_service,
)

__all__ = [
    "AuthConfigurationError",
    "FOUNDRY_SCOPE",
    "FoundryService",
    "get_auth_method",
    "get_credential",
    "get_foundry_service",
    "verify_token_acquisition",
]

