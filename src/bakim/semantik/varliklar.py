"""`varlik_bul`: yazım hatalı olabilecek bir adı kapalı listedeki değerlere eşler (Türkçe katlama, Damerau-Levenshtein,
ek almış hâller). Sayılar asla düzeltilmez. Karar modelindir; araç en iyi 3 adayı farklarıyla döner.
"""

import re
import sqlite3
from typing import Any

from bakim.contracts import QueryStep
from bakim.semantik.metrikler import DEGER_SQL, FILTRELER, ParametreHatasi, degerler, sade, secim, sorgu

EN_IYI = 3


def jetonla(metin: Any) -> list[str]:
    return re.findall(r"[a-z]+|[0-9]+", sade(metin))


def _dl(a: str, b: str) -> int:
    """Damerau-Levenshtein (bitişik yer değiştirme dahil) mesafesi."""
    onceki2: list[int] = []
    onceki = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        simdi = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            v = min(onceki[j] + 1, simdi[j - 1] + 1, onceki[j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                v = min(v, onceki2[j - 2] + 1)
            simdi[j] = v
        onceki2, onceki = onceki, simdi
    return onceki[-1]


EKLER = sorted(
    {"de", "da", "te", "ta", "den", "dan", "ten", "tan", "deki", "daki", "teki", "taki",
     "nin", "nun", "in", "un", "e", "a", "i", "u", "ye", "ya", "yi", "yu", "le", "la", "yle", "yla"},
    key=len, reverse=True,
)


def bulaniklik(uzunluk: int) -> int:
    """İzin verilen harf farkı, Lucene/Elasticsearch `fuzziness: AUTO` kuralı: 1–2 harf 0, 3–5 harf 1, daha uzun 2."""
    return 0 if uzunluk <= 2 else 1 if uzunluk <= 5 else 2


def _kokler(q: str) -> list[str]:
    """Kelimenin kendisi ve Türkçe hâl ekleri atılmış hâlleri ('haddehanede' → 'haddehane')."""
    return [q] + [q[: -len(e)] for e in EKLER if q.endswith(e) and len(q) > len(e)]


def _jeton_mesafe(q: str, a: str) -> int | None:
    if q == a:
        return 0
    if q.isdigit() or a.isdigit():
        return None
    d = min(_dl(k, a) for k in _kokler(q))
    return d if d <= bulaniklik(len(a)) else None


def _puan(sorgu_jetonlari: list[str], aday: list[str]) -> tuple[int, int, int] | None:
    """(adayda karşılığı olmayan sorgu kelimesi, toplam harf farkı, sorguda karşılığı olmayan aday kelimesi)."""
    eslesmeyen, harf, kapsanan = 0, 0, set()
    for q in sorgu_jetonlari:
        mesafeler = [(m, i) for i, a in enumerate(aday) if (m := _jeton_mesafe(q, a)) is not None]
        if mesafeler:
            m, i = min(mesafeler)
            harf += m
            kapsanan.add(i)
        else:
            eslesmeyen += 1
    if not kapsanan:
        return None
    return eslesmeyen, harf, sum(1 for i, a in enumerate(aday) if i not in kapsanan and a.isalpha())


def adaylar(sozluk: dict[str, list[tuple[str, Any]]], metin: str, tur: str | None = None) -> list[list[Any]]:
    """[tür, değer, ek bilgi, eşleşmeyen kelime, harf farkı, fazla kelime] satırları, en yakından uzağa, en fazla 3.

    Birebir eşleşme varsa yalnızca birebir eşleşenler döner; yoksa en az sorgu kelimesini karşılıksız bırakan adaylar.
    """
    q = jetonla(metin)
    birebir, sonuc = [], []
    for t, liste in sozluk.items():
        if tur and t != tur:
            continue
        for deger, ek in liste:
            metinler = [deger] + ([str(ek)] if ek and t in ("ekipman", "malzeme", "ariza_kodu") else [])
            if any(sade(m) == sade(metin) for m in metinler):
                birebir.append([t, deger, ek, 0, 0, 0])
                continue
            puanlar = [p for m in metinler if (p := _puan(q, jetonla(m))) is not None]
            if puanlar:
                sonuc.append([t, deger, ek, *min(puanlar)])
    if birebir:
        return birebir[:EN_IYI]
    sonuc.sort(key=lambda s: (s[3], s[4], s[5], s[0], s[1]))
    return [s for s in sonuc if s[3] == sonuc[0][3]][:EN_IYI]


def varlik_bul(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    """Metni kapalı listedeki değerlere eşler; `metin` boşsa türün bütün değerlerini listeler."""
    tur = secim("tur", argumanlar.get("tur"), list(FILTRELER), "") or None
    metin = str(argumanlar.get("metin") or "").strip()
    if not metin and not tur:
        raise ParametreHatasi(f"'metin' ya da 'tur' verilmeli. Türler: {', '.join(FILTRELER)}.")
    adim = sorgu(conn, DEGER_SQL, "", max_satir=5_000)
    if adim.hata:
        return [adim]
    sozluk = degerler(conn, adim.satirlar)
    if metin:
        satirlar = adaylar(sozluk, metin, tur)
        amac = (f"varlik_bul: '{metin}'" + (f" ({tur})" if tur else "")
                + " | eşleşmeyen kelime, harf farkı ve fazla kelime 0 ise birebir ya da ek almış hâli")
    else:
        satirlar = [[tur, d, ek, 0, 0, 0] for d, ek in sozluk.get(tur, [])]
        amac = f"varlik_bul: {tur} türünün bütün değerleri"
    adim.amac = amac
    adim.kolonlar = ["tur", "deger", "ek_bilgi", "eslesmeyen_kelime", "harf_farki", "fazla_kelime"]
    adim.satirlar = satirlar
    adim.satir_sayisi = len(satirlar)
    return [adim]
