"""One thin wrapper around the LLM provider. Every module calls THIS, never a vendor SDK directly.

* complete_json(system, user, PydanticModel) -> validated object (retries once with the error message)
* temperature 0, timeout, optional disk cache (LLM_CACHE_DIR) for cheap, reproducible evaluations
* LLM_PROVIDER=fake (default) needs no key: register canned answers with FakeLLM.register(...) in tests
* Prompts/answers contain CV text (personal data): they are NEVER logged, only sizes and hashes.
"""
import hashlib
import json
import logging
import re
import threading
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import settings

log = logging.getLogger("tawzeef.llm")
T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


def extract_json(text: str) -> dict:
    """Pull one JSON object out of a model answer (tolerates ```json fences and surrounding prose)."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in the model answer")
    return json.loads(t[start:end + 1])


class LLMClient(ABC):
    name = "base"
    model = ""

    def __init__(self):
        self.cache_enabled = True
        self._cache: dict[str, dict] = {}
        self._lock = threading.Lock()

    @abstractmethod
    def _complete(self, system: str, user: str, max_tokens: int) -> str: ...

    # ---- cache -------------------------------------------------------------------------------
    def _key(self, system: str, user: str, schema: type[BaseModel]) -> str:
        raw = "\x1f".join([self.name, self.model, schema.__name__, system, user])
        return hashlib.sha256(raw.encode()).hexdigest()

    def _cache_get(self, key: str):
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        if settings.llm_cache_dir:
            p = Path(settings.llm_cache_dir) / f"{key}.json"
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8"))
        return None

    def _cache_put(self, key: str, value: dict) -> None:
        with self._lock:
            self._cache[key] = value
        if settings.llm_cache_dir:
            Path(settings.llm_cache_dir).mkdir(parents=True, exist_ok=True)
            (Path(settings.llm_cache_dir) / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    # ---- public API --------------------------------------------------------------------------
    def complete_text(self, system: str, user: str, max_tokens: int = 1500) -> str:
        t0 = time.time()
        out = self._complete(system, user, max_tokens)
        log.info("llm text provider=%s in_chars=%d out_chars=%d secs=%.2f", self.name, len(system) + len(user), len(out), time.time() - t0)
        return out

    def complete_json(self, system: str, user: str, schema: type[T], *, max_tokens: int = 2000, retries: int = 1) -> T:
        key = self._key(system, user, schema)
        if self.cache_enabled:
            cached = self._cache_get(key)
            if cached is not None:
                return schema.model_validate(cached)
        instruction = (system + "\n\nReturn ONLY one JSON object that matches this JSON schema. "
                       "No prose, no code fences.\n" + json.dumps(schema.model_json_schema()))
        prompt, last_err = user, None
        for attempt in range(retries + 1):
            t0 = time.time()
            raw = self._complete(instruction, prompt, max_tokens)
            log.info("llm json provider=%s schema=%s attempt=%d in_chars=%d out_chars=%d secs=%.2f key=%s",
                     self.name, schema.__name__, attempt, len(instruction) + len(prompt), len(raw), time.time() - t0, key[:8])
            try:
                obj = schema.model_validate(extract_json(raw))
                if self.cache_enabled:
                    self._cache_put(key, obj.model_dump(mode="json"))
                return obj
            except (ValueError, ValidationError) as exc:  # JSONDecodeError and pydantic's ValidationError are ValueErrors
                last_err = exc
                prompt = user + f"\n\nYour previous answer was invalid ({str(exc)[:300]}). Return only valid JSON."
        raise LLMError(f"invalid structured output after {retries + 1} attempts: {str(last_err)[:300]}")


class FakeLLM(LLMClient):
    """Deterministic stand-in for tests/CI/dev. Register an answer per schema name (dict or callable(system, user))."""
    name, model = "fake", "fake"

    def __init__(self, responses: dict[str, object] | None = None):
        super().__init__()
        self.responses: dict[str, object] = dict(responses or {})
        self.calls: list[tuple[str, str]] = []

    def register(self, schema_name: str, payload: object) -> None:
        self.responses[schema_name] = payload

    def _complete(self, system: str, user: str, max_tokens: int) -> str:
        self.calls.append((system, user))
        for name, payload in self.responses.items():
            if name != "__text__" and f'"title": "{name}"' in system:
                out = payload(system, user) if isinstance(payload, Callable) else payload
                return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
        if "__text__" in self.responses and '"title"' not in system:
            return str(self.responses["__text__"])
        if '"title"' not in system:
            return "FAKE_LLM_RESPONSE"
        raise LLMError("FakeLLM has no registered response for this schema (use FakeLLM.register)")


class AnthropicLLM(LLMClient):
    name = "anthropic"

    def __init__(self):
        super().__init__()
        try:
            import anthropic
        except ImportError as exc:
            raise LLMError("pip install anthropic") from exc
        if not settings.llm_api_key or not settings.llm_model:
            raise LLMError("LLM_API_KEY and LLM_MODEL are required for LLM_PROVIDER=anthropic")
        self.model = settings.llm_model
        self._client = anthropic.Anthropic(api_key=settings.llm_api_key, timeout=settings.llm_timeout_s)

    def _complete(self, system: str, user: str, max_tokens: int) -> str:
        kwargs = dict(model=self.model, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}])
        try:
            msg = self._client.messages.create(temperature=0, **kwargs)
        except Exception as exc:  # some models reject the temperature parameter: retry without it
            if "temperature" not in str(exc).lower():
                raise LLMError(str(exc)[:300]) from exc
            msg = self._client.messages.create(**kwargs)
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


class OpenAILLM(LLMClient):
    name = "openai"

    def __init__(self):
        super().__init__()
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise LLMError("pip install openai") from exc
        if not settings.llm_api_key or not settings.llm_model:
            raise LLMError("LLM_API_KEY and LLM_MODEL are required for LLM_PROVIDER=openai")
        self.model = settings.llm_model
        self._client = OpenAI(api_key=settings.llm_api_key, timeout=settings.llm_timeout_s)

    def _complete(self, system: str, user: str, max_tokens: int) -> str:
        try:
            r = self._client.chat.completions.create(
                model=self.model, temperature=0, response_format={"type": "json_object"} if "JSON" in system else None,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        except Exception as exc:
            raise LLMError(str(exc)[:300]) from exc
        return r.choices[0].message.content or ""


_client: LLMClient | None = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        providers = {"fake": FakeLLM, "anthropic": AnthropicLLM, "openai": OpenAILLM}
        if settings.llm_provider not in providers:
            raise LLMError(f"unknown LLM_PROVIDER '{settings.llm_provider}' (use fake | anthropic | openai)")
        _client = providers[settings.llm_provider]()
    return _client


def set_llm(client: LLMClient | None) -> None:
    """Tests / evaluation scripts can swap the client."""
    global _client
    _client = client
