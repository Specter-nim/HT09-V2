"""Gestor persistente de contextos conversacionales por agente y sesión."""

from __future__ import annotations

import json
import secrets
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from services.db_service import (
    ensure_schema,
    execute_query,
    get_connection,
    get_database_backend,
)


class ConversationError(Exception):
    """Error base para operaciones sobre conversaciones."""


class ConversationNotFoundError(ConversationError):
    """La conversación no existe o expiró."""


class ConversationOwnershipError(ConversationError):
    """La conversación pertenece a otro agente o a otra sesión."""


class ConversationBusyError(ConversationError):
    """La conversación ya tiene una solicitud en curso."""


@dataclass
class ConversationRecord:
    """Estado de contexto conversacional aislado por sesión, agente y conversación."""

    conversation_id: str
    agent_key: str
    session_id: str
    created_at: float
    updated_at: float
    title: str = "Nueva conversación"
    last_response_id: str | None = None
    is_processing: bool = False
    user_name: str | None = None
    recent_user_messages: list[str] = field(default_factory=list)
    tracked_tickets: list[str] = field(default_factory=list)
    rejection_count: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


class ConversationService:
    """Administra contextos conversacionales aislados con persistencia en SQLite/PostgreSQL."""

    def __init__(
        self,
        ttl_seconds: int = 86400,
        max_conversations: int = 500,
        *,
        db_path: Path | None = None,
        use_db: bool = True,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_conversations = max_conversations
        self.db_path = db_path
        self.use_db = use_db
        self._schema_ready = False
        self._store: dict[str, ConversationRecord] = {}
        self._store_lock = threading.Lock()

    def _ensure_ready(self) -> None:
        if not self.use_db or self._schema_ready:
            return
        if self.db_path is not None or get_database_backend() == "sqlite":
            ensure_schema(db_path=self.db_path)
        self._schema_ready = True

    def _purge_expired_locked(self, now: float) -> None:
        expired_ids = [
            cid
            for cid, rec in self._store.items()
            if (now - rec.updated_at) > self.ttl_seconds and not rec.is_processing
        ]
        for cid in expired_ids:
            self._store.pop(cid, None)

        if len(self._store) >= self.max_conversations:
            candidates = sorted(
                (rec for rec in self._store.values() if not rec.is_processing),
                key=lambda r: r.updated_at,
            )
            excess = len(self._store) - self.max_conversations + 1
            for rec in candidates[:excess]:
                self._store.pop(rec.conversation_id, None)

    def create_conversation(
        self, agent_key: str, session_id: str, title: str = "Nueva conversación"
    ) -> ConversationRecord:
        """Crea un nuevo registro de conversación aislado por agente y sesión."""
        now = time.time()
        cid = f"conv_{secrets.token_urlsafe(18)}"
        clean_title = (title or "Nueva conversación").strip()[:80] or "Nueva conversación"
        record = ConversationRecord(
            conversation_id=cid,
            agent_key=agent_key,
            session_id=session_id,
            created_at=now,
            updated_at=now,
            title=clean_title,
        )
        with self._store_lock:
            self._purge_expired_locked(now)
            self._store[cid] = record

        if self.use_db:
            self._ensure_ready()
            with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
                execute_query(
                    conn,
                    backend,
                    """
                    INSERT INTO conversations (
                        conversation_id, agent_key, session_id, title,
                        user_name, last_response_id, rejection_count,
                        is_processing, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (cid, agent_key, session_id, clean_title, None, None, 0, 0, now, now),
                )
        return record

    def get_conversation(
        self, conversation_id: str, agent_key: str, session_id: str
    ) -> ConversationRecord:
        """Valida existencia, expiración y pertenencia a agente y sesión."""
        now = time.time()
        with self._store_lock:
            self._purge_expired_locked(now)
            record = self._store.get(conversation_id)

        if record is None and self.use_db:
            self._ensure_ready()
            with get_connection(readonly=True, db_path=self.db_path) as (conn, backend):
                row = execute_query(
                    conn,
                    backend,
                    """
                    SELECT conversation_id, agent_key, session_id, title,
                           user_name, last_response_id, rejection_count,
                           is_processing, created_at, updated_at
                    FROM conversations
                    WHERE conversation_id = ?
                    """,
                    (conversation_id,),
                ).fetchone()
                if row is not None:
                    msg_rows = execute_query(
                        conn,
                        backend,
                        """
                        SELECT content FROM messages
                        WHERE conversation_id = ? AND role = 'user'
                        ORDER BY id DESC LIMIT 4
                        """,
                        (conversation_id,),
                    ).fetchall()
                    recent_msgs = [str(m["content"])[:300] for m in reversed(msg_rows)]
                    record = ConversationRecord(
                        conversation_id=row["conversation_id"],
                        agent_key=row["agent_key"],
                        session_id=row["session_id"],
                        created_at=float(row["created_at"]),
                        updated_at=float(row["updated_at"]),
                        title=row["title"] or "Nueva conversación",
                        last_response_id=row["last_response_id"],
                        is_processing=bool(row["is_processing"]),
                        user_name=row["user_name"],
                        recent_user_messages=recent_msgs,
                        rejection_count=int(row["rejection_count"] or 0),
                    )
                    with self._store_lock:
                        self._store[conversation_id] = record

        if record is None or (now - record.updated_at) > self.ttl_seconds:
            raise ConversationNotFoundError(
                "La conversación solicitada no existe o ha expirado."
            )
        if record.session_id != session_id or record.agent_key != agent_key:
            raise ConversationOwnershipError(
                "La conversación no corresponde al agente o sesión actual."
            )
        return record

    def acquire_processing(self, record: ConversationRecord) -> None:
        """Bloquea la conversación durante una consulta activa."""
        with record._lock:
            if record.is_processing:
                raise ConversationBusyError(
                    "Ya existe una consulta en proceso para esta conversación."
                )
            record.is_processing = True

    def release_processing(
        self,
        record: ConversationRecord,
        *,
        last_response_id: str | None = None,
        user_name: str | None = None,
        user_message: str | None = None,
        ticket_ids: list[str] | None = None,
        increment_rejection: bool = False,
        title: str | None = None,
    ) -> None:
        """Libera el bloqueo de procesamiento y persiste el contexto actualizado."""
        now = time.time()
        with record._lock:
            if last_response_id:
                record.last_response_id = last_response_id
            if user_name:
                record.user_name = user_name
            if user_message:
                record.recent_user_messages.append(user_message[:300])
                if len(record.recent_user_messages) > 4:
                    record.recent_user_messages = record.recent_user_messages[-4:]
                if record.title == "Nueva conversación" and not title:
                    normalized = " ".join(user_message.split())
                    record.title = (
                        normalized if len(normalized) <= 40 else f"{normalized[:37].rstrip()}..."
                    )
            if title:
                record.title = title.strip()[:80] or record.title
            if ticket_ids:
                for tid in ticket_ids:
                    if tid not in record.tracked_tickets:
                        record.tracked_tickets.append(tid)
                if len(record.tracked_tickets) > 10:
                    record.tracked_tickets = record.tracked_tickets[-10:]
            if increment_rejection:
                record.rejection_count += 1
            record.updated_at = now
            record.is_processing = False

        if self.use_db:
            self._ensure_ready()
            with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
                execute_query(
                    conn,
                    backend,
                    """
                    UPDATE conversations
                    SET title = ?, user_name = ?, last_response_id = ?,
                        rejection_count = ?, is_processing = 0, updated_at = ?
                    WHERE conversation_id = ?
                    """,
                    (
                        record.title,
                        record.user_name,
                        record.last_response_id,
                        record.rejection_count,
                        record.updated_at,
                        record.conversation_id,
                    ),
                )

    def append_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        *,
        response_time_ms: int | None = None,
        source_type: str | None = None,
        tickets: list[dict[str, Any]] | None = None,
    ) -> None:
        """Guarda un mensaje del historial en la base de datos configurada."""
        if not self.use_db:
            return
        self._ensure_ready()
        now = time.time()
        tickets_json = json.dumps(tickets, ensure_ascii=False) if tickets else None
        with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
            execute_query(
                conn,
                backend,
                """
                INSERT INTO messages (
                    conversation_id, role, content, response_time_ms,
                    source_type, tickets_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conversation_id,
                    role,
                    content,
                    response_time_ms,
                    source_type,
                    tickets_json,
                    now,
                ),
            )

    def list_session_conversations(self, session_id: str) -> list[dict[str, Any]]:
        """Recupera las conversaciones y mensajes persistidos para la sesión actual."""
        if not self.use_db:
            with self._store_lock:
                return [
                    {
                        "id": rec.conversation_id,
                        "agentId": rec.agent_key,
                        "title": rec.title,
                        "createdAt": int(rec.created_at * 1000),
                        "updatedAt": int(rec.updated_at * 1000),
                        "messages": [],
                    }
                    for rec in sorted(
                        self._store.values(), key=lambda r: r.updated_at, reverse=True
                    )
                    if rec.session_id == session_id
                ]

        self._ensure_ready()
        cutoff = time.time() - self.ttl_seconds
        with get_connection(readonly=True, db_path=self.db_path) as (conn, backend):
            conv_rows = execute_query(
                conn,
                backend,
                """
                SELECT conversation_id, agent_key, title, created_at, updated_at
                FROM conversations
                WHERE session_id = ? AND updated_at >= ?
                ORDER BY updated_at DESC
                LIMIT 50
                """,
                (session_id, cutoff),
            ).fetchall()

            output: list[dict[str, Any]] = []
            for crow in conv_rows:
                cid = crow["conversation_id"]
                msg_rows = execute_query(
                    conn,
                    backend,
                    """
                    SELECT role, content, response_time_ms, source_type, tickets_json, created_at
                    FROM messages
                    WHERE conversation_id = ?
                    ORDER BY id ASC
                    """,
                    (cid,),
                ).fetchall()
                messages: list[dict[str, Any]] = []
                for mrow in msg_rows:
                    parsed_tickets = None
                    if mrow["tickets_json"]:
                        try:
                            parsed_tickets = json.loads(mrow["tickets_json"])
                        except json.JSONDecodeError:
                            parsed_tickets = None
                    messages.append(
                        {
                            "role": mrow["role"],
                            "content": mrow["content"],
                            "responseTimeMs": mrow["response_time_ms"],
                            "sourceType": mrow["source_type"],
                            "tickets": parsed_tickets,
                            "timestamp": int(float(mrow["created_at"]) * 1000),
                        }
                    )
                output.append(
                    {
                        "id": cid,
                        "agentId": crow["agent_key"],
                        "title": crow["title"],
                        "createdAt": int(float(crow["created_at"]) * 1000),
                        "updatedAt": int(float(crow["updated_at"]) * 1000),
                        "messages": messages,
                    }
                )
            return output

    def rename_conversation(
        self, conversation_id: str, session_id: str, title: str
    ) -> bool:
        """Renombra una conversación perteneciente a la sesión actual."""
        clean_title = title.strip()[:80]
        if not clean_title:
            return False

        updated_local = False
        with self._store_lock:
            rec = self._store.get(conversation_id)
            if rec is not None and rec.session_id == session_id:
                rec.title = clean_title
                rec.updated_at = time.time()
                updated_local = True

        if not self.use_db:
            return updated_local

        self._ensure_ready()
        with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
            row = execute_query(
                conn,
                backend,
                "SELECT session_id FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None or row["session_id"] != session_id:
                return False
            execute_query(
                conn,
                backend,
                "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ?",
                (clean_title, time.time(), conversation_id),
            )
            return True

    def delete_conversation(self, conversation_id: str, session_id: str) -> bool:
        """Elimina el contexto y mensajes de una conversación perteneciente a la sesión."""
        deleted_local = False
        with self._store_lock:
            record = self._store.get(conversation_id)
            if record is not None and record.session_id == session_id:
                self._store.pop(conversation_id, None)
                deleted_local = True

        if not self.use_db:
            return deleted_local

        self._ensure_ready()
        with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
            row = execute_query(
                conn,
                backend,
                "SELECT session_id FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if row is None or row["session_id"] != session_id:
                return False
            execute_query(
                conn,
                backend,
                "DELETE FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            )
            execute_query(
                conn,
                backend,
                "DELETE FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            )
            return True

    def clear_session(self, session_id: str) -> int:
        """Elimina todos los contextos y mensajes asociados a una sesión."""
        with self._store_lock:
            to_remove = [
                cid
                for cid, rec in self._store.items()
                if rec.session_id == session_id
            ]
            for cid in to_remove:
                self._store.pop(cid, None)

        if not self.use_db:
            return len(to_remove)

        self._ensure_ready()
        with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
            rows = execute_query(
                conn,
                backend,
                "SELECT conversation_id FROM conversations WHERE session_id = ?",
                (session_id,),
            ).fetchall()
            cids = [r["conversation_id"] for r in rows]
            for cid in cids:
                execute_query(
                    conn,
                    backend,
                    "DELETE FROM messages WHERE conversation_id = ?",
                    (cid,),
                )
            execute_query(
                conn,
                backend,
                "DELETE FROM conversations WHERE session_id = ?",
                (session_id,),
            )
            return len(cids)

    def check_rate_limit(
        self,
        bucket_key: str,
        *,
        max_requests: int = 30,
        window_seconds: int = 60,
    ) -> tuple[bool, int]:
        """Aplica límite de solicitudes por usuario/sesión usando la base de datos."""
        if not self.use_db:
            return True, max_requests

        self._ensure_ready()
        now = time.time()
        with get_connection(readonly=False, db_path=self.db_path) as (conn, backend):
            row = execute_query(
                conn,
                backend,
                "SELECT window_start, request_count FROM rate_limits WHERE bucket_key = ?",
                (bucket_key,),
            ).fetchone()
            if row is None or (now - float(row["window_start"])) >= window_seconds:
                execute_query(
                    conn,
                    backend,
                    """
                    INSERT INTO rate_limits (bucket_key, window_start, request_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(bucket_key) DO UPDATE SET window_start = ?, request_count = 1
                    """,
                    (bucket_key, now, now),
                )
                return True, max_requests - 1

            count = int(row["request_count"])
            if count >= max_requests:
                return False, 0

            execute_query(
                conn,
                backend,
                "UPDATE rate_limits SET request_count = ? WHERE bucket_key = ?",
                (count + 1, bucket_key),
            )
            return True, max_requests - (count + 1)

    def count_session_conversations(self, session_id: str) -> int:
        """Retorna la cantidad de conversaciones activas para una sesión."""
        now = time.time()
        if not self.use_db:
            with self._store_lock:
                self._purge_expired_locked(now)
                return sum(1 for rec in self._store.values() if rec.session_id == session_id)

        self._ensure_ready()
        cutoff = now - self.ttl_seconds
        with get_connection(readonly=True, db_path=self.db_path) as (conn, backend):
            row = execute_query(
                conn,
                backend,
                "SELECT COUNT(*) AS cnt FROM conversations WHERE session_id = ? AND updated_at >= ?",
                (session_id, cutoff),
            ).fetchone()
            return int(row["cnt"]) if row else 0


_conversation_service_instance: ConversationService | None = None


def get_conversation_service() -> ConversationService:
    """Retorna la instancia singleton del gestor de conversaciones."""
    global _conversation_service_instance
    if _conversation_service_instance is None:
        _conversation_service_instance = ConversationService()
    return _conversation_service_instance
