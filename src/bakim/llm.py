import os
import re

from openai import OpenAI

from bakim import config  # noqa: F401

GIZLI_KALIP = re.compile(r"(sk-[A-Za-z0-9_\-*]{6,}|AIza[0-9A-Za-z_\-]{10,}|Bearer\s+\S+)")

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODEL = "gemini-3.1-flash-lite"
GEMINI_EK = {"reasoning_effort": "medium"}
REASONING_VARSAYILAN = "varsayilan"


def _ayar(ad: str, varsayilan: str = "") -> str:
    return (os.getenv(ad) or varsayilan).strip().strip('"').strip("'").strip()


def ozel_uc() -> bool:
    """`LLM_URL` tanımlıysa uygulama Gemini yerine o OpenAI-uyumlu uca (vLLM, Ollama, iç ağ) gider."""
    return bool(_ayar("LLM_URL"))


def _gemini_anahtari() -> str:
    anahtar = _ayar("GEMINI_API_KEY")
    if anahtar:
        return anahtar
    if "generativelanguage" in _ayar("LLM_BASE_URL"):
        return _ayar("LLM_API_KEY")
    return ""


def baglanti_ayarlari() -> dict[str, str]:
    """Uç nokta, anahtar ve model. `LLM_URL` varsa `LLM_API_KEY` ve `LLM_MODEL` ile o uç; yoksa Gemini."""
    if ozel_uc():
        return {
            "base_url": _ayar("LLM_URL"),
            "api_key": _ayar("LLM_API_KEY"),
            "model": _ayar("LLM_MODEL"),
        }
    return {
        "base_url": _ayar("GEMINI_URL", GEMINI_URL),
        "api_key": _gemini_anahtari(),
        "model": _ayar("GEMINI_MODEL", GEMINI_MODEL),
    }


def ayar_adlari() -> dict[str, str]:
    """Hata mesajlarında gösterilecek ayar adları, aktif uca göre."""
    if ozel_uc():
        return {"model": "LLM_MODEL", "api_key": "LLM_API_KEY"}
    return {"model": "GEMINI_MODEL", "api_key": "GEMINI_API_KEY"}


def ek_parametreler() -> dict:
    """Model çağrısına eklenen parametreler; Gemini'de varsayılan reasoning medium, `LLM_REASONING_EFFORT` ile ezilir."""
    ek = {} if ozel_uc() else dict(GEMINI_EK)
    reasoning = _ayar("LLM_REASONING_EFFORT").lower()
    if reasoning == REASONING_VARSAYILAN:
        ek.pop("reasoning_effort", None)
    elif reasoning:
        ek["reasoning_effort"] = reasoning
    return ek


def get_model() -> str:
    model = baglanti_ayarlari()["model"]
    if not model:
        raise RuntimeError(f"{ayar_adlari()['model']} tanımlı değil (.env dosyasına bakın)")
    return model


def get_client() -> OpenAI:
    ayarlar = baglanti_ayarlari()
    return OpenAI(
        base_url=ayarlar["base_url"],
        api_key=ayarlar["api_key"] or "unset",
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
    adlar = ayar_adlari()
    if adlar["model"] in metin or "api_key" in metin.lower() or ad == "AuthenticationError" or kod == 401:
        return "LLM bağlantı ayarları eksik veya hatalı (`.env`). Demo için `BAKIM_UI_MOCK=1` ile başlatabilirsiniz."
    if ad in {"APIConnectionError", "APITimeoutError", "ConnectError", "ConnectionError", "TimeoutError"}:
        return "LLM sunucusuna ulaşılamadı veya yanıt zaman aşımına uğradı. Bağlantıyı kontrol edip tekrar deneyin."
    if ad == "BadRequestError" or kod == 400:
        return (
            "LLM sağlayıcısı isteği reddetti (400). En sık sebep geçersiz API anahtarı ya da yanlış model adı; "
            f"`{adlar['api_key']}` ve `{adlar['model']}` ayarlarını kontrol edin."
        )
    if ad in {"NotFoundError", "PermissionDeniedError"} or kod in (403, 404):
        return f"LLM sağlayıcısı modeli bulamadı veya erişim izni vermedi. `{adlar['model']}` ayarını kontrol edin."
    if ad == "RateLimitError" or kod == 429:
        return "LLM sağlayıcısı istek sınırına ulaştı (429). Biraz bekleyip tekrar deneyin."
    return "Soru işlenirken beklenmeyen bir hata oluştu."
