"""Google Gemini adapter (the only file that imports the Google SDK).

Tries models in order; moves on when one is overloaded (5xx), times out, or is out of
quota (429; quotas are per model).
Each attempt has a hard timeout and NO hidden SDK retries, so a request is bounded
by roughly len(models) * timeout_s.
"""

import logging

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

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


class GeminiProvider:
    def __init__(self, api_key: str, models: list[str], timeout_s: float):
        if not models:
            raise ValueError("at least one model required")
        self.models = models
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(timeout_s * 1000),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate(self, system: str, prompt: str) -> ModelReply:
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=_Reply,
            temperature=0.2,
        )
        failures = []
        for model in self.models:
            try:
                resp = self._client.models.generate_content(
                    model=model, contents=prompt, config=config
                )
            except errors.ServerError as e:  # 5xx: overloaded / deadline
                failures.append(f"{model}: {e.code}")
                log.warning("gemini %s unavailable (%s), trying next", model, e.code)
                continue
            except (httpx.TimeoutException, httpx.TransportError) as e:
                failures.append(f"{model}: {type(e).__name__}")
                log.warning("gemini %s network error (%s), trying next", model, type(e).__name__)
                continue
            except errors.ClientError as e:
                if e.code == 429:  # rate limit / daily quota for this model
                    failures.append(f"{model}: 429")
                    log.warning("gemini %s quota exceeded, trying next", model)
                    continue
                # Other 4xx (bad key, bad model name, bad request): retrying won't help.
                log.error("gemini %s rejected request: %s", model, e.code)
                raise AiUnavailable(f"{model}: {e.code} {e.status}") from e
            try:
                parsed = _Reply.model_validate_json(resp.text or "")
            except ValidationError as e:
                raise AiBadResponse(f"{model}: reply not in expected JSON shape") from e
            return ModelReply(parsed.answer, parsed.verdict, parsed.sensitive, model)
        msg = "all models failed: " + ", ".join(failures)
        if all(f.endswith(": 429") for f in failures):
            raise AiQuotaExceeded(msg)
        raise AiUnavailable(msg)
