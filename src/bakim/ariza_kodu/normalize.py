"""Teknisyen notlarının normalizasyonu.

Büyük harfli notlar Türkçe bilmeyen bir sistemle büyütülmüş ("BILGILENDIRILDI", "ÇALIŞTI");
I harfinin aslında ı mı i mi olduğu geri kazanılamıyor. Bu yüzden karşılaştırma için
I, İ, ı ve i tek harfe (i) katlanır. Katlama karakter karakter yapılır ve uzunluğu korur;
böylece katlanmış metinde bulunan kalıp sınırları orijinal metne de uygulanabilir.
"""

import re
import unicodedata

KISALTMALAR = {"rlmn": "rulman"}

ON_EKLER = (
    "vardiya devrinde fark edildi",
    "gece vardiyasi",
    "acil çağri",
    "operatör bildirdi",
)

SON_EKLER = (
    r"takip edilecek",
    r"\d+ kişi çalişti",
    r"ustabaşi bilgilendirildi",
    r"hat yeniden devreye alindi",
    r"parça bekleniyor",
)

_ON_EK_RE = re.compile(r"^\s*(?:" + "|".join(map(re.escape, ON_EKLER)) + r")\s*[:,\-]\s*")
_SON_EK_RE = re.compile(r"\s*(?:[.,]|\s-)\s*(?:" + "|".join(SON_EKLER) + r")\s*\.?\s*$")
_KISALTMA_RE = re.compile(r"\b(" + "|".join(map(re.escape, KISALTMALAR)) + r")\b")
_BOSLUK_RE = re.compile(r"\s+")
_KENAR = " .,;:-"


def turkce_kucuk(metin: str) -> str:
    """Türkçe kurallarıyla küçük harf: I → ı, İ → i."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def katla(metin: str) -> str:
    """Uzunluğu koruyarak küçük harfe çevirir ve I/İ/ı/i ayrımını kaldırır."""
    return "".join("i" if ch in "Iİı" else ch.lower() for ch in metin)


def _cekirdek_araligi(katli: str) -> tuple[int, int]:
    bas, son = 0, len(katli)
    while True:
        m = _ON_EK_RE.match(katli, bas, son)
        if not m or m.end() == bas:
            break
        bas = m.end()
    while True:
        m = _SON_EK_RE.search(katli[bas:son])
        if not m or m.start() == 0:
            break
        son = bas + m.start()
    return bas, son


def _hazirla(metin: str | None) -> str:
    return unicodedata.normalize("NFC", metin or "")


def temiz_not(metin: str | None) -> str:
    """Kalıp ön/son ekleri atılmış not; harfler olduğu gibi kalır (LLM'e gösterilen metin)."""
    metin = _hazirla(metin)
    bas, son = _cekirdek_araligi(katla(metin))
    return _BOSLUK_RE.sub(" ", metin[bas:son]).strip(_KENAR)


def normalize_not(metin: str | None) -> str:
    """Karşılaştırma ve gruplama anahtarı: katlanmış, ekleri atılmış, kısaltmaları açılmış not."""
    metin = _hazirla(metin)
    katli = katla(metin)
    bas, son = _cekirdek_araligi(katli)
    cekirdek = _KISALTMA_RE.sub(lambda m: KISALTMALAR[m.group(1)], katli[bas:son])
    return _BOSLUK_RE.sub(" ", cekirdek).strip(_KENAR)
