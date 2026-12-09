"""Provider abstraction for Milo's language model. Backend only: credentials never reach the browser.

A provider receives one `LlmRequest` (a fixed system prompt, a few short messages) and returns text. It knows nothing about
children, consent or safety; `app/milo_ai.py` decides what may be sent and checks what comes back. To add a provider,
implement `LlmProvider.complete` and register it in `PROVIDERS`.

Data sent to a provider is exactly the `LlmRequest` fields. Nothing is logged by this module except the provider name and
HTTP status class; request and response bodies are never logged.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from app.config import Settings

log = logging.getLogger("birge.llm")


class LlmError(Exception):
    """Any provider failure. `kind` is one of: not_configured, timeout, rate_limited, auth, upstream, bad_response."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True)
class LlmMessage:
    role: str  # "user" | "assistant"
    content: str


@dataclass(frozen=True)
class LlmRequest:
    system: str
    messages: list[LlmMessage]
    max_tokens: int = 300


class LlmProvider(Protocol):
    name: str
    model: str

    def complete(self, req: LlmRequest) -> str: ...


@dataclass
class AnthropicProvider:
    """Anthropic Messages API over HTTPS. Uses the synchronous httpx client with a hard timeout and no retries."""

    api_key: str
    model: str
    timeout: float = 12.0
    base_url: str = "https://api.anthropic.com"
    name: str = field(default="anthropic", init=False)

    def complete(self, req: LlmRequest) -> str:
        body = {
            "model": self.model,
            "max_tokens": req.max_tokens,
            # Claude Haiku 5.5 rejects non-default sampling parameters (400), so none are sent. Thinking is off and
            # effort low: short chat answers, and thinking tokens would otherwise eat the small max_tokens budget.
            "thinking": {"type": "disabled"},
            "output_config": {"effort": "low"},
            "system": req.system,
            "messages": [{"role": m.role, "content": m.content} for m in req.messages],
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        try:
            r = httpx.post(f"{self.base_url}/v1/messages", json=body, headers=headers, timeout=self.timeout)
        except httpx.TimeoutException:
            raise LlmError("timeout") from None
        except httpx.HTTPError:
            raise LlmError("upstream") from None
        if r.status_code in (401, 403):
            log.warning("milo provider rejected credentials (HTTP %s)", r.status_code)
            raise LlmError("auth")
        if r.status_code == 429:
            raise LlmError("rate_limited")
        if r.status_code >= 400:
            log.warning("milo provider error (HTTP %s)", r.status_code)
            raise LlmError("upstream")
        try:
            data = r.json()
            text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise LlmError("bad_response") from None
        if not text.strip():
            raise LlmError("bad_response")
        return text


PROVIDERS = {"anthropic": AnthropicProvider}


def build_provider(settings: Settings) -> LlmProvider | None:
    """None when Milo's AI is not configured (empty provider or key, or an unknown provider name)."""
    name = settings.milo_provider.strip().lower()
    if not name or not settings.milo_api_key.strip() or name not in PROVIDERS:
        return None
    return PROVIDERS[name](
        api_key=settings.milo_api_key.strip(), model=settings.milo_model, timeout=settings.milo_timeout_seconds
    )
