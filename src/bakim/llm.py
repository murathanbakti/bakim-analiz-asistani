import os

from openai import OpenAI

from bakim import config  # noqa: F401


def get_model() -> str:
    model = os.getenv("LLM_MODEL")
    if not model:
        raise RuntimeError("LLM_MODEL tanımlı değil (.env dosyasına bakın)")
    return model


def get_client() -> OpenAI:
    return OpenAI(
        base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        api_key=os.getenv("LLM_API_KEY") or "unset",
        timeout=float(os.getenv("LLM_TIMEOUT", "120")),
    )
