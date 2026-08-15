"""Gateway MultiPost AI (Módulo 1) — FastAPI.

Ponto de entrada de ingestão. Qualquer agente publica enviando o payload
minimalista (agent/brand/objective/content); o pipeline cuida do resto.

Rodar local:
    uvicorn services.gateway.app.main:app --reload
"""
from __future__ import annotations

import logging
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException

from packages.contracts.content_draft import ContentDraft, IngestRequest
from services.gateway.app.adapters import build_queue, build_repository
from services.gateway.app.domain.normalizer import normalize

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="MultiPost AI — Gateway", version="0.1.0")

_repo = build_repository()
_queue = build_queue()

# Workspace de demonstração; em produção vem do resolve da API key (RBAC).
DEMO_WORKSPACE = UUID("00000000-0000-0000-0000-000000000001")


async def resolve_workspace(x_api_key: str | None = Header(default=None)) -> UUID:
    """Auth stub. Substituir por lookup de api_keys.key_hash + escopos (RBAC)."""
    if x_api_key is None:
        # em dev permitimos sem chave; em prod isto vira 401
        return DEMO_WORKSPACE
    return DEMO_WORKSPACE


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/ingest", response_model=ContentDraft, status_code=202)
async def ingest(
    req: IngestRequest,
    workspace_id: UUID = Depends(resolve_workspace),
) -> ContentDraft:
    """Recebe conteúdo de um agente, normaliza e enfileira para revisão.

    Idempotente: reenvio do mesmo conteúdo retorna o draft já existente.
    """
    if not req.content.strip():
        raise HTTPException(status_code=422, detail="content vazio")

    draft = normalize(workspace_id, req)

    existing = await _repo.get_by_idempotency_key(
        str(workspace_id), draft.idempotency_key
    )
    if existing is not None:
        return existing

    await _repo.save(draft)
    await _queue.publish(
        "content.normalized",
        {"workspace_id": str(workspace_id), "post_id": str(draft.id)},
    )
    return draft
