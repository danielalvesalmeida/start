"""Testes do caminho de ingestão: normalização + idempotência."""
from uuid import UUID

from fastapi.testclient import TestClient

from services.gateway.app.domain.normalizer import compute_idempotency_key, normalize
from services.gateway.app.main import app
from packages.contracts.content_draft import IngestRequest

client = TestClient(app)
WS = UUID("00000000-0000-0000-0000-000000000001")


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_normalize_derives_fields():
    req = IngestRequest(
        agent="Claude",
        brand="Aparência Fina",
        objective="Instagram",
        content="Nova coleção chegou! #luxo #moda",
    )
    draft = normalize(WS, req)
    assert draft.agent == "Claude"
    assert "luxo" in draft.hashtags and "moda" in draft.hashtags
    assert draft.title
    assert draft.idempotency_key == compute_idempotency_key(str(WS), req)


def test_ingest_is_idempotent():
    body = {"agent": "Claude", "brand": "X", "objective": "Instagram", "content": "olá mundo"}
    first = client.post("/v1/ingest", json=body).json()
    second = client.post("/v1/ingest", json=body).json()
    assert first["id"] == second["id"]  # mesmo conteúdo → mesmo draft


def test_ingest_rejects_empty():
    r = client.post("/v1/ingest", json={"agent": "Claude", "content": "   "})
    assert r.status_code == 422
