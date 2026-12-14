import os

from openai import OpenAI

from bakim import config  # noqa: F401


def _ayar(ad: str, varsayilan: str = "") -> str:
    return (os.getenv(ad) or varsayilan).strip().strip('"').strip("'").strip()


def get_model() -> str:
    model = _ayar("LLM_MODEL")
    if not model:
        raise RuntimeError("LLM_MODEL tanımlı değil (.env dosyasına bakın)")
    return model


def get_client() -> OpenAI:
    return OpenAI(
        base_url=_ayar("LLM_BASE_URL", "https://api.openai.com/v1"),
        api_key=_ayar("LLM_API_KEY") or "unset",
        timeout=float(os.getenv("LLM_TIMEOUT", "120")),
    )
