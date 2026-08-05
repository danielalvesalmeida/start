"""Adapters concretos. In-memory por padrão (rodam sem infra); trocáveis por
Redis/Postgres em produção via variável de ambiente, sem tocar no domínio.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from packages.contracts.content_draft import ContentDraft

log = logging.getLogger("gateway")


class InMemoryContentRepository:
    def __init__(self) -> None:
        self._by_key: dict[str, ContentDraft] = {}

    async def save(self, draft: ContentDraft) -> None:
        self._by_key[f"{draft.workspace_id}:{draft.idempotency_key}"] = draft

    async def get_by_idempotency_key(
        self, workspace_id: str, key: str
    ) -> ContentDraft | None:
        return self._by_key.get(f"{workspace_id}:{key}")


class LoggingQueue:
    """Fila de referência: loga o evento. Substituir por RedisStreamsQueue."""

    async def publish(self, topic: str, payload: dict[str, Any]) -> None:
        log.info("event topic=%s payload=%s", topic, json.dumps(payload, default=str))


def build_repository() -> InMemoryContentRepository:
    # TODO: if os.getenv("DATABASE_URL"): return PostgresContentRepository(...)
    return InMemoryContentRepository()


def build_queue() -> LoggingQueue:
    # TODO: if os.getenv("REDIS_URL"): return RedisStreamsQueue(...)
    return LoggingQueue()
