"""Pruebas de preparación para producción (Vercel, auth dual, persistencia y acceso directo)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app as app_module
from services.auth_service import AuthConfigurationError, get_auth_method, get_credential
from services.conversation_service import ConversationService


class _FakeFoundry:
    def ask_agent(self, agent_key: str, prompt: str, **kwargs) -> dict:
        return {
            "logical_key": agent_key,
            "agent_name": "GootWorkPeople" if agent_key == "people" else "GootWorkSupport",
            "response_id": "resp_prod_1",
            "text": (
                "Soy GootWork People, respuesta de prueba."
                if agent_key == "people"
                else "Soy GootWork Support, respuesta de prueba."
            ),
            "used_dynamic_tools": False,
            "has_file_search": True,
        }


class ProductionReadinessTests(unittest.TestCase):
    def test_wsgi_app_exposed(self) -> None:
        self.assertIsNotNone(app_module.app)

    def test_production_auth_rejects_device_code_and_requires_secret(self) -> None:
        with patch.dict(
            os.environ,
            {
                "AZURE_TENANT_ID": "00000000-0000-0000-0000-000000000001",
                "AZURE_AUTH_MODE": "production",
                "AZURE_AUTH_METHOD": "device_code",
            },
            clear=False,
        ):
            with self.assertRaises(AuthConfigurationError):
                get_auth_method()

        with patch.dict(
            os.environ,
            {
                "AZURE_TENANT_ID": "00000000-0000-0000-0000-000000000001",
                "AZURE_AUTH_MODE": "production",
                "AZURE_AUTH_METHOD": "client_secret",
                "AZURE_CLIENT_ID": "",
                "AZURE_CLIENT_SECRET": "",
            },
            clear=False,
        ):
            with self.assertRaises(AuthConfigurationError):
                get_credential(force_refresh=True)

    def test_direct_access_without_demo_code_and_persistent_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "test_conv.db"
            conv_svc = ConversationService(db_path=db_file, use_db=True)
            flask_app = app_module.create_app(
                foundry_service=_FakeFoundry(),
                conversation_service=conv_svc,
            )
            client = flask_app.test_client()

            with patch.dict(
                os.environ,
                {"AZURE_AUTH_MODE": "production"},
                clear=False,
            ):
                os.environ.pop("DEMO_ACCESS_CODE", None)

                # Página principal abre directamente sin redirecciones ni código
                home = client.get("/")
                self.assertEqual(home.status_code, 200)

                # Rutas antiguas de código de demostración eliminadas
                self.assertEqual(client.get("/api/auth/status").status_code, 404)
                self.assertEqual(client.post("/api/auth/demo", json={"code": "x"}).status_code, 404)
                self.assertEqual(client.post("/api/auth/logout").status_code, 404)

                # Chat directo con ambos agentes sin errores 401/403
                chat_resp = client.post(
                    "/api/chat",
                    json={"agent": "people", "message": "Hola, me llamo Adriel"},
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(chat_resp.status_code, 200)
                cid = chat_resp.get_json()["conversation_id"]

                support_resp = client.post(
                    "/api/chat",
                    json={"agent": "support", "message": "¿Cómo recupero mi contraseña?"},
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(support_resp.status_code, 200)

                # Renombrar
                ren = client.patch(
                    f"/api/conversations/{cid}",
                    json={"title": "Consulta de Adriel"},
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(ren.status_code, 200)

                # Recuperar historial tras recarga (GET /api/conversations)
                hist = client.get(
                    "/api/conversations",
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(hist.status_code, 200)
                convs = hist.get_json()["conversations"]
                self.assertEqual(len(convs), 2)
                titles = {c["title"] for c in convs}
                self.assertIn("Consulta de Adriel", titles)

    def test_db_backed_rate_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "rate.db"
            conv_svc = ConversationService(db_path=db_file, use_db=True)
            for _ in range(3):
                allowed, _ = conv_svc.check_rate_limit("bucket-1", max_requests=3, window_seconds=60)
                self.assertTrue(allowed)
            allowed_4th, remaining = conv_svc.check_rate_limit(
                "bucket-1", max_requests=3, window_seconds=60
            )
            self.assertFalse(allowed_4th)
            self.assertEqual(remaining, 0)


if __name__ == "__main__":
    unittest.main()
