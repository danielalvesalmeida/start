"""Modelo canônico compartilhado (Etapa 2 — Normalizador).

Este é o contrato único que todo agente vira depois da ingestão. Gateway, workers
e conectores dependem apenas disto — nunca do payload cru de cada agente.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class PostStatus(str, Enum):
    ingested = "ingested"
    normalized = "normalized"
    reviewed = "reviewed"
    strategized = "strategized"
    scheduled = "scheduled"
    publishing = "publishing"
    published = "published"
    failed = "failed"


class MediaRef(BaseModel):
    kind: str  # image | video | doc
    url: str
    meta: dict[str, Any] = Field(default_factory=dict)


class ContentDraft(BaseModel):
    """Saída do Normalizador — o 'post' antes do fan-out por rede."""

    id: UUID = Field(default_factory=uuid4)
    workspace_id: UUID
    agent: str
    brand: str | None = None
    idempotency_key: str
    status: PostStatus = PostStatus.normalized

    title: str | None = None
    summary: str | None = None
    caption: str | None = None
    body: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    cta: str | None = None
    links: list[str] = Field(default_factory=list)
    language: str | None = None
    category: str | None = None
    tags: list[str] = Field(default_factory=list)
    persona: str | None = None
    objective: str | None = None
    priority: int = 5
    media: list[MediaRef] = Field(default_factory=list)

    raw_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class IngestRequest(BaseModel):
    """O payload minimalista que qualquer agente envia (item do prompt).

    Tudo além disto é derivado automaticamente pelo pipeline.
    """

    agent: str
    brand: str | None = None
    objective: str | None = None  # pode ser a rede-alvo ou um objetivo de negócio
    content: str
    # campos opcionais que, se vierem, evitam trabalho de inferência:
    title: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    media: list[MediaRef] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
