"""Normalizador (Módulo 2).

Converte o IngestRequest cru de qualquer agente no ContentDraft canônico.
Regras de inferência leves ficam aqui; enriquecimento pesado (SEO, estratégia)
é responsabilidade dos workers a jusante.
"""
from __future__ import annotations

import hashlib
import re
from uuid import UUID

from packages.contracts.content_draft import ContentDraft, IngestRequest, PostStatus

_HASHTAG_RE = re.compile(r"#(\w+)")


def compute_idempotency_key(workspace_id: str, req: IngestRequest) -> str:
    """Reentrega de fila ou POST duplicado nunca geram post duplicado."""
    base = f"{workspace_id}|{req.agent}|{req.brand}|{req.objective}|{req.content}"
    return hashlib.sha256(base.encode()).hexdigest()


def normalize(workspace_id: UUID, req: IngestRequest) -> ContentDraft:
    caption = req.content.strip()

    # deriva hashtags do corpo se o agente não as enviou explicitamente
    hashtags = req.hashtags or _HASHTAG_RE.findall(caption)

    # título: usa o enviado, senão a primeira frase curta
    title = req.title
    if not title:
        first = re.split(r"[.!?\n]", caption, maxsplit=1)[0].strip()
        title = first[:120] or None

    summary = caption[:280] if caption else None

    return ContentDraft(
        workspace_id=workspace_id,
        agent=req.agent,
        brand=req.brand,
        idempotency_key=compute_idempotency_key(str(workspace_id), req),
        status=PostStatus.normalized,
        title=title,
        summary=summary,
        caption=caption,
        body=caption,
        hashtags=[h.lstrip("#") for h in hashtags],
        objective=req.objective,
        media=req.media,
        raw_payload=req.model_dump(),
    )
