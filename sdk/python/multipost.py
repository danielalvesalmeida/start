"""SDK Python mínimo — um agente publica em uma linha.

    from multipost import MultiPost
    MultiPost("http://localhost:8000", api_key="...").publish(
        agent="Claude", brand="Aparência Fina", objective="Instagram", content="..."
    )
"""
from __future__ import annotations

from typing import Any

import httpx


class MultiPost:
    def __init__(self, base_url: str, api_key: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self._headers = {"x-api-key": api_key} if api_key else {}

    def publish(
        self, *, agent: str, content: str, brand: str | None = None,
        objective: str | None = None, **extra: Any,
    ) -> dict[str, Any]:
        payload = {
            "agent": agent, "content": content,
            "brand": brand, "objective": objective, "extra": extra,
        }
        r = httpx.post(f"{self.base_url}/v1/ingest", json=payload, headers=self._headers)
        r.raise_for_status()
        return r.json()
