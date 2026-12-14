"""Gerçek agent ile demo agent arasında seçim ve güvenli çağrı."""

import inspect
import os
import re
from collections.abc import Callable
from dataclasses import dataclass

from bakim.contracts import AgentResult
from bakim.ui import mock_agent
from bakim.ui.izleme import IzlenenIstemci, Olay

AnswerFn = Callable[..., AgentResult]

GIZLI_KALIP = re.compile(r"(sk-[A-Za-z0-9_\-*]{6,}|AIza[0-9A-Za-z_\-]{10,}|Bearer\s+\S+)")


@dataclass
class AgentKaynagi:
    answer: AnswerFn
    mod: str
    neden: str
    model: str

    @property
    def demo(self) -> bool:
        return self.mod == "demo"


def mock_istendi() -> bool:
    return os.getenv("BAKIM_UI_MOCK", "").strip().lower() in {"1", "true", "evet", "yes"}


def agent_sec() -> AgentKaynagi:
    """`BAKIM_UI_MOCK` yoksa ve `bakim.agent` import edilebiliyorsa gerçek agent'ı seçer."""
    if mock_istendi():
        return AgentKaynagi(mock_agent.answer, "demo", "BAKIM_UI_MOCK=1 ile açıldı", mock_agent.MODEL_ADI)
    try:
        from bakim.agent import answer
    except Exception as exc:
        return AgentKaynagi(
            mock_agent.answer,
            "demo",
            f"`bakim.agent` yüklenemedi ({type(exc).__name__})",
            mock_agent.MODEL_ADI,
        )
    return AgentKaynagi(answer, "canli", "`bakim.agent.answer`", os.getenv("LLM_MODEL") or "LLM_MODEL tanımsız")


def gizle(metin: str) -> str:
    """Hata metinlerinde olası anahtar/token parçalarını maskeler."""
    return GIZLI_KALIP.sub("***", metin)


def hata_aciklamasi(exc: Exception) -> str:
    ad = type(exc).__name__
    metin = str(exc)
    if isinstance(exc, FileNotFoundError):
        return "Analiz veritabanı bulunamadı. `uv run python scripts/build_db.py` ile oluşturun."
    if "LLM_MODEL" in metin or "api_key" in metin.lower() or ad == "AuthenticationError":
        return "LLM bağlantı ayarları eksik veya hatalı (`.env`). Demo için `BAKIM_UI_MOCK=1` ile başlatabilirsiniz."
    if ad in {"APIConnectionError", "APITimeoutError", "ConnectError", "TimeoutError"}:
        return "LLM sunucusuna ulaşılamadı veya yanıt zaman aşımına uğradı. Bağlantıyı kontrol edip tekrar deneyin."
    if ad == "BadRequestError":
        return (
            "LLM sağlayıcısı isteği reddetti (400). En sık sebep geçersiz API anahtarı ya da yanlış model adı; "
            "`LLM_API_KEY` ve `LLM_MODEL` ayarlarını kontrol edin."
        )
    if ad in {"NotFoundError", "PermissionDeniedError"}:
        return "LLM sağlayıcısı modeli bulamadı veya erişim izni vermedi. `LLM_MODEL` ve `LLM_BASE_URL` ayarlarını kontrol edin."
    if ad == "RateLimitError":
        return "LLM sağlayıcısı istek sınırına ulaştı. Biraz bekleyip tekrar deneyin."
    return "Soru işlenirken beklenmeyen bir hata oluştu."


def istemci_kabul_eder(fonksiyon: AnswerFn) -> bool:
    try:
        return "client" in inspect.signature(fonksiyon).parameters
    except (TypeError, ValueError):
        return False


def guvenli_cevap(
    kaynak: AgentKaynagi,
    soru: str,
    gecmis: list[dict] | None,
    olaylar: list[Olay] | None = None,
) -> tuple[AgentResult, str | None]:
    """Agent'ı çağırır; hata olursa `durum='hata'` olan bir sonuç ve teknik ayrıntı döndürür.

    `olaylar` verilirse ve agent `client=` kabul ediyorsa, model ve araç çağrıları bu listeye yazılır.
    """
    try:
        ek: dict = {}
        if olaylar is not None and not kaynak.demo and istemci_kabul_eder(kaynak.answer):
            from bakim.llm import get_client

            ek["client"] = IzlenenIstemci(get_client(), olaylar)
        sonuc = kaynak.answer(soru, gecmis=gecmis or None, **ek)
        if isinstance(sonuc, dict):
            sonuc = AgentResult.model_validate(sonuc)
        return sonuc, None
    except Exception as exc:
        return (
            AgentResult(soru=soru, cevap=hata_aciklamasi(exc), durum="hata", model=kaynak.model),
            gizle(f"{type(exc).__name__}: {exc}")[:800],
        )


def gecmis_olustur(mesajlar: list[dict], tur_sayisi: int = 6) -> list[dict]:
    """Sohbet geçmişini OpenAI mesaj biçiminde (role/content) son turlarla sınırlar."""
    gecmis: list[dict] = []
    for mesaj in mesajlar:
        if mesaj["rol"] == "user":
            gecmis.append({"role": "user", "content": mesaj["icerik"]})
        else:
            gecmis.append({"role": "assistant", "content": mesaj["sonuc"]["cevap"]})
    return gecmis[-2 * tur_sayisi :]
