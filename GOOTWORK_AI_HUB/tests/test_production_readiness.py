"""Pruebas de preparación para producción (Vercel, auth dual, persistencia y demo gate)."""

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
            "text": "Soy GootWork People, respuesta de prueba.",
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

    def test_demo_access_gate_and_persistent_history(self) -> None:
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
                {"DEMO_ACCESS_CODE": "SENATI-2026", "FLASK_SECRET_KEY": "test-secret-key"},
                clear=False,
            ):
                # Sin código -> 401
                denied = client.post(
                    "/api/chat",
                    json={"agent": "people", "message": "Hola"},
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(denied.status_code, 401)

                # Código inválido -> 401
                bad_login = client.post("/api/auth/demo", json={"code": "wrong"})
                self.assertEqual(bad_login.status_code, 401)

                # Código válido -> 200 y cookie HttpOnly
                ok_login = client.post("/api/auth/demo", json={"code": "SENATI-2026"})
                self.assertEqual(ok_login.status_code, 200)

                # Chat y persistencia en BD
                chat_resp = client.post(
                    "/api/chat",
                    json={"agent": "people", "message": "Hola, me llamo Adriel"},
                    headers={"X-Session-ID": "tab-demo"},
                )
                self.assertEqual(chat_resp.status_code, 200)
                cid = chat_resp.get_json()["conversation_id"]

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
                self.assertEqual(len(convs), 1)
                self.assertEqual(convs[0]["title"], "Consulta de Adriel")
                self.assertEqual(len(convs[0]["messages"]), 2)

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
