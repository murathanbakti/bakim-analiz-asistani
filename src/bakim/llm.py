import os
import re

from openai import OpenAI

from bakim import config  # noqa: F401

GIZLI_KALIP = re.compile(r"(sk-[A-Za-z0-9_\-*]{6,}|AIza[0-9A-Za-z_\-]{10,}|Bearer\s+\S+)")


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


def gizle(metin: str) -> str:
    """Hata metinlerinde olası anahtar/token parçalarını maskeler."""
    return GIZLI_KALIP.sub("***", metin)


def hata_aciklamasi(exc: Exception) -> str:
    """Hatayı kullanıcıya gösterilecek, sağlayıcı ayrıntısı içermeyen bir Türkçe metne çevirir."""
    ad = type(exc).__name__
    metin = str(exc)
    kod = getattr(exc, "status_code", None)
    if isinstance(exc, FileNotFoundError):
        return "Analiz veritabanı bulunamadı. `uv run python scripts/build_db.py` ile oluşturun."
    if kod == 402:
        return (
            "LLM sağlayıcısı isteği ödeme/bakiye nedeniyle reddetti (402). Sağlayıcı hesabının bakiyesi "
            "veya harcama sınırı dolmuş olabilir; bu düzelene kadar canlı agent cevap üretemez."
        )
    if "LLM_MODEL" in metin or "api_key" in metin.lower() or ad == "AuthenticationError" or kod == 401:
        return "LLM bağlantı ayarları eksik veya hatalı (`.env`). Demo için `BAKIM_UI_MOCK=1` ile başlatabilirsiniz."
    if ad in {"APIConnectionError", "APITimeoutError", "ConnectError", "ConnectionError", "TimeoutError"}:
        return "LLM sunucusuna ulaşılamadı veya yanıt zaman aşımına uğradı. Bağlantıyı kontrol edip tekrar deneyin."
    if ad == "BadRequestError" or kod == 400:
        return (
            "LLM sağlayıcısı isteği reddetti (400). En sık sebep geçersiz API anahtarı ya da yanlış model adı; "
            "`LLM_API_KEY` ve `LLM_MODEL` ayarlarını kontrol edin."
        )
    if ad in {"NotFoundError", "PermissionDeniedError"} or kod in (403, 404):
        return "LLM sağlayıcısı modeli bulamadı veya erişim izni vermedi. `LLM_MODEL` ve `LLM_BASE_URL` ayarlarını kontrol edin."
    if ad == "RateLimitError" or kod == 429:
        return "LLM sağlayıcısı istek sınırına ulaştı (429). Biraz bekleyip tekrar deneyin."
    return "Soru işlenirken beklenmeyen bir hata oluştu."
