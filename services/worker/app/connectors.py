"""Publisher (Módulo 6) — contrato desacoplado de conectores.

Adicionar uma rede = implementar SocialConnectorPort e registrá-la. O núcleo do
worker não conhece nenhuma rede específica.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Credentials:
    platform_id: str
    secret: dict[str, Any]


@dataclass
class PreparedPost:
    """Variante já adaptada à rede (limites de caracteres, formato de mídia)."""

    text: str
    media_urls: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class PublishResult:
    external_id: str
    url: str | None = None


@dataclass
class PostStatus:
    external_id: str
    state: str  # live | removed | pending


@dataclass
class Analytics:
    external_id: str
    metrics: dict[str, Any]


class SocialConnectorPort(Protocol):
    platform_id: str

    async def authenticate(self, creds: Credentials) -> None: ...
    async def publish(self, post: PreparedPost) -> PublishResult: ...
    async def update(self, external_id: str, post: PreparedPost) -> PublishResult: ...
    async def delete(self, external_id: str) -> None: ...
    async def get_status(self, external_id: str) -> PostStatus: ...
    async def get_analytics(self, external_id: str) -> Analytics: ...


# Registry simples de conectores por platform_id.
_REGISTRY: dict[str, SocialConnectorPort] = {}


def register(connector: SocialConnectorPort) -> None:
    _REGISTRY[connector.platform_id] = connector


def get(platform_id: str) -> SocialConnectorPort:
    if platform_id not in _REGISTRY:
        raise KeyError(f"nenhum conector registrado para '{platform_id}'")
    return _REGISTRY[platform_id]


class DryRunConnector:
    """Conector de referência para dev/testes: não chama rede externa.

    Copie este esqueleto para criar instagram.py, linkedin.py, etc.
    """

    def __init__(self, platform_id: str) -> None:
        self.platform_id = platform_id
        self._counter = 0

    async def authenticate(self, creds: Credentials) -> None:
        return None

    async def publish(self, post: PreparedPost) -> PublishResult:
        self._counter += 1
        return PublishResult(external_id=f"{self.platform_id}-{self._counter}")

    async def update(self, external_id: str, post: PreparedPost) -> PublishResult:
        return PublishResult(external_id=external_id)

    async def delete(self, external_id: str) -> None:
        return None

    async def get_status(self, external_id: str) -> PostStatus:
        return PostStatus(external_id=external_id, state="live")

    async def get_analytics(self, external_id: str) -> Analytics:
        return Analytics(external_id=external_id, metrics={"impressions": 0})
