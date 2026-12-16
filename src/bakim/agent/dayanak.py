"""Sayı-dayanak kontrolü: cevaptaki her sayının bir sorgu sonucunda karşılığı var mı?

Kaba bir ağdır: kaynağı hiçbir sorguda olmayan sayıyı (kafadan hesap, uydurma) yakalar, ama sayının
doğru satırdan ve doğru iddia için alındığını kanıtlamaz. Sayı bütün sorgu sonuçlarında aranır;
sonuç kümesi büyükse rastgele bir sayı da tesadüfen eşleşebilir.

Bilerek hoşgörülüdür: yuvarlama, Türkçe/İngilizce ondalık ayırıcı, yüzde ↔ oran ve "bin/milyon"
ölçekleri kabul edilir. Yıl (2010–2039 arası tek başına duran dört haneli sayılar), tarih, kod
(EKP-0050, M01, 2025-Q3, 6312-2RS, 22320 E), küçük sabitler (SABIT_SAYILAR) ve sorunun kendisinde
geçen sayılar kontrol dışıdır. Metin hücrelerindeki sayılar (parça adı, teknisyen notu) kaynak sayılır.
"""

import math
import re
from collections.abc import Iterable
from typing import Any

SABIT_SAYILAR = {0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.0, 18.0, 100.0}

_KOD_DESENI = re.compile(
    r"""
    \d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?
    | \d{1,2}[./]\d{1,2}[./]\d{4}
    | \d{4}-(?:Q[1-4]|\d{2})
    | \b[Qq][1-4]\b
    | \b[A-Za-zÇĞİÖŞÜçğıöşü]+[-_]?\d[\w-]*
    | \b\d+[-_][A-Za-z][\w-]*
    | \b\d+-\d+[A-Za-z][\w-]*
    | \b\d{4,}\s[A-Z]\b
    | \d{1,2}:\d{2}
    | (?<![\d.,])20[1-3]\d(?![\d.,])
    """,
    re.VERBOSE,
)
_SAYI_DESENI = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)*)(?:\s*(milyon|bin)\b)?", re.IGNORECASE)


def _adaylar(metin: str) -> list[tuple[float, int]]:
    """Bir sayı metninin olası değerlerini (değer, ondalık hane) olarak döner."""
    nokta, virgul = metin.count("."), metin.count(",")
    adaylar: list[tuple[float, int]] = []

    def ekle(temiz: str) -> None:
        try:
            deger = float(temiz)
        except ValueError:
            return
        ondalik = len(temiz.split(".")[1]) if "." in temiz else 0
        adaylar.append((deger, ondalik))

    if nokta and virgul:
        if metin.rfind(",") > metin.rfind("."):
            ekle(metin.replace(".", "").replace(",", "."))
        else:
            ekle(metin.replace(",", ""))
    elif virgul:
        if virgul == 1:
            ekle(metin.replace(",", "."))
        ekle(metin.replace(",", ""))
    elif nokta:
        if nokta == 1:
            ekle(metin)
        ekle(metin.replace(".", ""))
    else:
        ekle(metin)
    return adaylar


def cevaptaki_sayilar(metin: str) -> list[tuple[str, list[tuple[float, int]]]]:
    """Cevap metnindeki kontrol edilecek sayıları ve olası değerlerini çıkarır."""
    temiz = _KOD_DESENI.sub(" ", metin or "")
    sonuc = []
    for eslesme in _SAYI_DESENI.finditer(temiz):
        ham, olcek = eslesme.group(1), (eslesme.group(2) or "").lower()
        us = {"milyon": 6, "bin": 3}.get(olcek, 0)
        adaylar = [(d * 10 ** us, o - us) for d, o in _adaylar(ham)]
        if adaylar:
            sonuc.append((eslesme.group(0).strip(), adaylar))
    return sonuc


def _sayiya_cevir(deger: Any) -> float | None:
    if isinstance(deger, bool) or deger is None:
        return None
    if isinstance(deger, (int, float)):
        return float(deger) if math.isfinite(float(deger)) else None
    if isinstance(deger, str):
        try:
            return float(deger.strip())
        except ValueError:
            return None
    return None


def _metindeki_sayilar(metin: str) -> set[float]:
    sayilar: set[float] = set()
    for _, adaylar in cevaptaki_sayilar(metin):
        sayilar.update(d for d, _ in adaylar)
    sayilar.update(float(y) for y in re.findall(r"\d+", metin))
    return sayilar


def kaynak_sayilari(satir_kumeleri: Iterable[list[list[Any]]], ekstra_metinler: Iterable[str] = ()) -> list[float]:
    """Sorgu sonuçlarındaki ve verilen metinlerdeki (ör. soru) tüm sayıları toplar."""
    sayilar: set[float] = set(SABIT_SAYILAR)
    for satirlar in satir_kumeleri:
        for satir in satirlar:
            for hucre in satir:
                deger = _sayiya_cevir(hucre)
                if deger is not None:
                    sayilar.add(deger)
                    sayilar.add(abs(deger))
                    sayilar.add(deger * 100)
                elif isinstance(hucre, str) and any(k.isdigit() for k in hucre):
                    sayilar.update(_metindeki_sayilar(hucre))
    for metin in ekstra_metinler:
        sayilar.update(_metindeki_sayilar(metin or ""))
    return list(sayilar)


def _eslesir(deger: float, ondalik: int, kaynak: float) -> bool:
    """Cevaptaki sayı, kaynağın yazıldığı basamağa yuvarlanmış hâli mi (yarım birim)."""
    return abs(deger - kaynak) <= 0.5 * 10 ** (-ondalik) + 1e-9


def dayanaksiz_sayilar(cevap: str, kaynaklar: list[float]) -> list[str]:
    """Cevapta geçip hiçbir kaynakta karşılığı bulunmayan sayıları döner."""
    eksikler = []
    for metin, adaylar in cevaptaki_sayilar(cevap):
        if not any(_eslesir(d, o, k) for d, o in adaylar for k in kaynaklar):
            eksikler.append(metin)
    return eksikler


def metinde_gecmeyen_satirlar(cevap: str, satirlar: list[list[Any]]) -> list[str]:
    """Sayısal hücrelerinden hiçbiri cevap metninde geçmeyen satırların ilk metin hücresini döner."""
    adaylar = [a for _, liste in cevaptaki_sayilar(cevap) for a in liste]
    eksikler = []
    for satir in satirlar:
        degerler = [d for d in (_sayiya_cevir(h) for h in satir) if d is not None]
        if not degerler:
            continue
        if not any(_eslesir(d, o, k) or _eslesir(d, o, k * 100) for d, o in adaylar for k in degerler):
            eksikler.append(next((str(h) for h in satir if isinstance(h, str) and h.strip()), str(satir[0])))
    return eksikler
