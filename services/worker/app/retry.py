"""Política de retry com backoff exponencial + Dead Letter Queue (Módulo 6/confiabilidade).

Usada por todos os estágios do worker. O conector não sabe de retry — é política
do worker, conforme decidido na arquitetura.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar

log = logging.getLogger("worker.retry")

T = TypeVar("T")


async def with_backoff(
    fn: Callable[[], Awaitable[T]],
    *,
    max_attempts: int = 5,
    base_delay: float = 2.0,
    on_dead_letter: Callable[[Exception], Awaitable[None]] | None = None,
) -> T:
    """Tenta `fn` com backoff 2s, 4s, 8s, 16s… Ao esgotar, encaminha à DLQ."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001 — worker precisa capturar tudo
            last_exc = exc
            if attempt == max_attempts:
                break
            delay = base_delay * (2 ** (attempt - 1))
            log.warning("tentativa %s falhou: %s — retry em %ss", attempt, exc, delay)
            await asyncio.sleep(delay)

    assert last_exc is not None
    log.error("esgotadas %s tentativas — enviando à DLQ: %s", max_attempts, last_exc)
    if on_dead_letter is not None:
        await on_dead_letter(last_exc)
    raise last_exc
