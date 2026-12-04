"""Pruebas de memoria conversacional, aislamiento y concurrencia."""

from __future__ import annotations

import unittest

from services.conversation_service import (
    ConversationBusyError,
    ConversationOwnershipError,
    ConversationService,
)


class ConversationServiceTests(unittest.TestCase):
    def test_isolation_across_sessions_and_agents(self) -> None:
        svc = ConversationService(use_db=False)
        c_people = svc.create_conversation("people", "sess-a")
        svc.acquire_processing(c_people)
        svc.release_processing(
            c_people,
            last_response_id="resp_1",
            user_name="Adriel",
            user_message="Me llamo Adriel",
        )

        # Misma sesión, distinto agente -> prohibido
        with self.assertRaises(ConversationOwnershipError):
            svc.get_conversation(c_people.conversation_id, "support", "sess-a")

        # Distinta sesión (recarga / otro usuario), mismo agente -> prohibido
        with self.assertRaises(ConversationOwnershipError):
            svc.get_conversation(c_people.conversation_id, "people", "sess-b")

        # Misma sesión y agente -> conserva nombre y response_id
        loaded = svc.get_conversation(c_people.conversation_id, "people", "sess-a")
        self.assertEqual(loaded.user_name, "Adriel")
        self.assertEqual(loaded.last_response_id, "resp_1")

    def test_name_update_and_new_conversation_isolation(self) -> None:
        svc = ConversationService(use_db=False)
        c1 = svc.create_conversation("people", "sess-a")
        svc.acquire_processing(c1)
        svc.release_processing(c1, user_name="Adriel", last_response_id="r1")
        svc.acquire_processing(c1)
        svc.release_processing(c1, user_name="Carlos", last_response_id="r2")
        self.assertEqual(c1.user_name, "Carlos")

        # Nueva conversación en la misma sesión no hereda nombre privado ni response_id
        c2 = svc.create_conversation("people", "sess-a")
        self.assertIsNone(c2.user_name)
        self.assertIsNone(c2.last_response_id)

    def test_concurrency_lock(self) -> None:
        svc = ConversationService(use_db=False)
        c = svc.create_conversation("support", "sess-a")
        svc.acquire_processing(c)
        with self.assertRaises(ConversationBusyError):
            svc.acquire_processing(c)
        svc.release_processing(c)


if __name__ == "__main__":
    unittest.main()
