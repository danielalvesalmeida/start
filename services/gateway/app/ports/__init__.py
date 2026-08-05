"""Ports (interfaces) do domínio. Adapters concretos vivem em app/adapters."""
from __future__ import annotations

from typing import Any, Protocol

from packages.contracts.content_draft import ContentDraft


class QueuePort(Protocol):
    """Publica eventos para o próximo estágio do pipeline."""

    async def publish(self, topic: str, payload: dict[str, Any]) -> None: ...


class ContentRepositoryPort(Protocol):
    """Persiste o ContentDraft normalizado (idempotente por idempotency_key)."""

    async def save(self, draft: ContentDraft) -> None: ...
    async def get_by_idempotency_key(
        self, workspace_id: str, key: str
    ) -> ContentDraft | None: ...
