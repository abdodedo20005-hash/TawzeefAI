"""Check your LLM settings with one tiny request (costs a fraction of a cent). Usage: python manage.py llm-check"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import BaseModel  # noqa: E402

from app.config import settings  # noqa: E402
from app.llm import FallbackLLM, LLMClient, LLMError, get_llm  # noqa: E402


class Ping(BaseModel):
    ok: bool
    arabic_hello: str
    sum: int


def check(client: LLMClient, label: str) -> bool:
    t0 = time.time()
    try:
        out = client.complete_json("You are a connectivity test endpoint.",
                                   "Return ok=true, arabic_hello = the Arabic word for hello, and sum = 17 + 25.", Ping, max_tokens=200)
    except LLMError as exc:
        print(f"[FAIL] {label}: {exc}")
        return False
    good = out.ok and out.sum == 42
    arabic_hello = ascii(out.arabic_hello)
    print(f"[{'OK' if good else 'WARN'}] {label}: model={client.model} secs={time.time() - t0:.1f} arabic={arabic_hello} sum={out.sum}")
    return good


def main() -> int:
    if settings.llm_provider == "fake" and not settings.llm_providers:
        print("No real LLM configured: nothing to check. Set LLM_PROVIDERS=groq,gemini (free) or LLM_PROVIDER (see .env.example).")
        return 2
    client = get_llm()
    if isinstance(client, FallbackLLM):
        results = [check(c, f"{'primary' if i == 0 else 'fallback ' + str(i)} ({c.name})") for i, c in enumerate(client.chain)]
        return 0 if all(results) else 1
    return 0 if check(client, client.name) else 1


if __name__ == "__main__":
    sys.exit(main())
