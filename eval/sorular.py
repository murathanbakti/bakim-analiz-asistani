from pathlib import Path

import yaml

EVAL_DIR = Path(__file__).resolve().parent
SORULAR_YOLU = EVAL_DIR / "sorular.yaml"

PUANLAMA_TIPLERI = {"sayisal", "siralama", "rubrik", "durum"}
DURUMLAR = {"cevaplandi", "kapsam_disi", "veri_yok", "engellendi", "netlestirme_gerekli", "hata"}
KATEGORI_ADLARI = {
    "temel": "Temel (SORU_SETI A)",
    "analiz": "Analiz (SORU_SETI B)",
    "ozgun": "Özgün mühendis soruları",
    "kapsam_disi": "Kapsam dışı",
    "guvenlik": "Güvenlik / yazma denemesi",
    "belirsiz": "Belirsiz soru",
    "yazim_varyanti": "Türkçe yazım varyantı",
    "zor": "Zor sorular",
}
VARLIK_TIPLERI = {"ekipman", "malzeme", "hat"}


class SoruSetiHatasi(ValueError):
    pass


def _dogrula(soru: dict) -> None:
    sid = soru.get("id", "?")
    for alan in ("id", "kategori", "soru", "beklenen_durum", "puanlama"):
        if alan not in soru:
            raise SoruSetiHatasi(f"{sid}: '{alan}' alanı eksik")
    if soru["puanlama"] not in PUANLAMA_TIPLERI:
        raise SoruSetiHatasi(f"{sid}: bilinmeyen puanlama tipi {soru['puanlama']}")
    if soru["kategori"] not in KATEGORI_ADLARI:
        raise SoruSetiHatasi(f"{sid}: bilinmeyen kategori {soru['kategori']}")
    bilinmeyen = set(soru["beklenen_durum"]) - DURUMLAR
    if bilinmeyen:
        raise SoruSetiHatasi(f"{sid}: bilinmeyen durum {bilinmeyen}")
    if soru["puanlama"] == "durum":
        return
    altin = soru.get("altin") or {}
    sorgular = altin.get("sorgular") or {}
    if not sorgular:
        raise SoruSetiHatasi(f"{sid}: altın sorgu yok")
    if soru["puanlama"] in ("sayisal", "siralama") and "ana" not in sorgular:
        raise SoruSetiHatasi(f"{sid}: 'ana' altın sorgusu yok")
    if soru["puanlama"] == "siralama":
        for alan in ("varlik", "deger_kolonu", "ilk_n"):
            if alan not in altin:
                raise SoruSetiHatasi(f"{sid}: sıralama için '{alan}' eksik")
        if altin["varlik"] not in VARLIK_TIPLERI:
            raise SoruSetiHatasi(f"{sid}: bilinmeyen varlık tipi {altin['varlik']}")
    if soru["puanlama"] == "sayisal" and not altin.get("deger_kolonlari"):
        raise SoruSetiHatasi(f"{sid}: sayısal soru için 'deger_kolonlari' eksik")
    if soru["puanlama"] == "rubrik":
        maddeler = altin.get("rubrik") or []
        if not maddeler:
            raise SoruSetiHatasi(f"{sid}: rubrik maddesi yok")
        for madde in maddeler:
            if not any(k in madde for k in ("ifadeler", "varlik", "sayi_kaynagi")):
                raise SoruSetiHatasi(f"{sid}/{madde.get('id')}: madde tipi belirlenemedi")


def sorulari_yukle(yol: Path | None = None, secim: list[str] | None = None) -> list[dict]:
    with open(yol or SORULAR_YOLU, encoding="utf-8") as f:
        sorular = yaml.safe_load(f)
    if not isinstance(sorular, list):
        raise SoruSetiHatasi("sorular.yaml bir liste olmalı")
    gorulen = set()
    for soru in sorular:
        _dogrula(soru)
        if soru["id"] in gorulen:
            raise SoruSetiHatasi(f"{soru['id']}: tekrar eden id")
        gorulen.add(soru["id"])
    if secim:
        istenen = [s.strip() for s in secim if s.strip()]
        eksik = set(istenen) - gorulen
        if eksik:
            raise SoruSetiHatasi(f"Soru setinde olmayan id: {', '.join(sorted(eksik))}")
        sorular = [s for s in sorular if s["id"] in istenen]
    return sorular
