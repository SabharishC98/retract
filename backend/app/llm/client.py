import asyncio
import json
import logging
from typing import Protocol, TypeVar
from groq import AsyncGroq, RateLimitError, APIError
from pydantic import BaseModel, ValidationError
from app.config import get_settings
from app.errors import LLMError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    async def complete_json(self, system: str, user: str, model_cls: type[T]) -> T: ...

    async def complete_text(self, system: str, user: str) -> str: ...

    async def health(self) -> bool: ...


class GroqLLMClient:
    """Async Groq LLM client using openai/gpt-oss-120b with reasoning_effort='low'."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self._api_key = api_key if api_key is not None else settings.groq_api_key
        self._model = model or settings.groq_model
        self._client = AsyncGroq(api_key=self._api_key or "missing-key")

    async def _call_with_backoff(
        self,
        messages: list[dict[str, str]],
        json_mode: bool = False,
    ) -> str:
        if not self._api_key:
            raise LLMError("GROQ_API_KEY is not configured")

        kwargs: dict = {
            "model": self._model,
            "messages": messages,
            "extra_body": {"reasoning_effort": "low"},
            "temperature": 0.2,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        delays = [0.5, 1.5, 3.5]
        last_exc: Exception | None = None
        for attempt in range(len(delays) + 1):
            try:
                resp = await self._client.chat.completions.create(**kwargs)
                content = resp.choices[0].message.content
                if content is None:
                    raise LLMError("Empty response from Groq LLM")
                return content
            except RateLimitError as exc:
                last_exc = exc
                if attempt < len(delays):
                    wait_s = delays[attempt]
                    resp = getattr(exc, "response", None)
                    headers = getattr(resp, "headers", None) if resp is not None else None
                    if headers:
                        ra = headers.get("retry-after") or headers.get("Retry-After")
                        if ra is not None:
                            try:
                                wait_s = max(0.1, min(float(ra), 30.0))
                            except ValueError:
                                pass
                    await asyncio.sleep(wait_s)
                    continue
                logger.warning("Groq rate limit exceeded: %s", exc)
                raise LLMError("Upstream LLM rate limit exceeded. Please retry shortly.") from exc
            except APIError as exc:
                logger.warning("Groq API error: %s", exc)
                raise LLMError("Upstream LLM request failed.") from exc
            except LLMError:
                raise
            except Exception as exc:
                logger.exception("Unexpected LLM error")
                raise LLMError("Unexpected LLM failure.") from exc

        logger.warning("Groq rate limit exceeded after retries: %s", last_exc)
        raise LLMError("Upstream LLM rate limit exceeded. Please retry shortly.")

    async def complete_text(self, system: str, user: str) -> str:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        return (await self._call_with_backoff(messages, json_mode=False)).strip()

    async def complete_json(self, system: str, user: str, model_cls: type[T]) -> T:
        schema_hint = json.dumps(model_cls.model_json_schema(), indent=2)
        sys_prompt = f"{system}\n\nRespond ONLY with valid JSON matching this schema:\n{schema_hint}"
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user},
        ]

        raw = await self._call_with_backoff(messages, json_mode=True)
        try:
            return model_cls.model_validate_json(raw)
        except (ValidationError, ValueError) as first_err:
            # One repair retry
            repair_messages = [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user},
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": f"Your previous JSON failed validation: {first_err}. Return ONLY corrected valid JSON.",
                },
            ]
            repaired = await self._call_with_backoff(repair_messages, json_mode=True)
            try:
                return model_cls.model_validate_json(repaired)
            except (ValidationError, ValueError) as second_err:
                logger.warning("LLM returned invalid JSON after repair retry: %s", second_err)
                raise LLMError("LLM returned invalid JSON after repair retry.") from second_err

    async def health(self) -> bool:
        return bool(self._api_key)


_llm_singleton: LLMClient | None = None


def get_llm_client() -> LLMClient:
    global _llm_singleton
    if _llm_singleton is None:
        _llm_singleton = GroqLLMClient()
    return _llm_singleton
