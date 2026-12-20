"""Anthropic Claude adapter (the only file that imports the Anthropic SDK).

Same contract as GeminiProvider: generate(system, prompt) -> ModelReply, with the reply
forced into the {answer, verdict, sensitive} JSON shape by structured outputs.
Chosen for Arabic quality (Egyptian dialect) after Gemini's Arabic answers were judged weak.
"""

import logging

import anthropic
from pydantic import BaseModel

from app.services.ai_service import (
    AiBadResponse,
    AiQuotaExceeded,
    AiUnavailable,
    ModelReply,
    Verdict,
)

log = logging.getLogger("veo.ai")


class _Reply(BaseModel):
    answer: str
    verdict: Verdict
    sensitive: bool


class AnthropicProvider:
    def __init__(self, api_key: str, model: str, timeout_s: float, effort: str = "low"):
        self.model = model
        self.effort = effort  # short spoken answers: low effort keeps latency down
        # One retry at most, so a request stays bounded by about 2 * timeout_s.
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=1)

    def generate(self, system: str, prompt: str) -> ModelReply:
        try:
            resp = self._client.messages.parse(
                model=self.model,
                max_tokens=4000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": self.effort},
                output_format=_Reply,
            )
        except anthropic.RateLimitError as e:
            log.warning("claude %s rate limited", self.model)
            raise AiQuotaExceeded(f"{self.model}: 429") from e
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
            log.error("claude %s: key rejected (%s)", self.model, e.status_code)
            raise AiUnavailable(f"{self.model}: key rejected ({e.status_code})") from e
        except anthropic.APIStatusError as e:
            log.warning("claude %s error %s: %s", self.model, e.status_code, e.message)
            raise AiUnavailable(f"{self.model}: {e.status_code}") from e
        except anthropic.APIConnectionError as e:  # includes timeouts
            log.warning("claude %s network error (%s)", self.model, type(e).__name__)
            raise AiUnavailable(f"{self.model}: {type(e).__name__}") from e
        if resp.stop_reason == "refusal":
            raise AiBadResponse(f"{self.model}: declined to answer")
        if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
            raise AiBadResponse(f"{self.model}: reply not in expected JSON shape")
        r = resp.parsed_output
        return ModelReply(r.answer, r.verdict, r.sensitive, self.model)


class FallbackProvider:
    """Tries providers in order (e.g. Claude, then Gemini) when one is unavailable."""

    def __init__(self, providers: list):
        self.providers = providers

    def generate(self, system: str, prompt: str) -> ModelReply:
        last: Exception | None = None
        for p in self.providers:
            try:
                return p.generate(system, prompt)
            except (AiUnavailable, AiBadResponse) as e:
                log.warning("provider %s failed (%s), trying next", type(p).__name__, e)
                last = e
        raise last or AiUnavailable("no AI provider configured")
