"""Veri sorumlusunun karantina ve düzeltme kararları (data/kalite/kararlar.csv).

Her satır tek bir karardır:
- `duzelt`: kaydın bir kolonuna doğru değer verilir; kurallar düzeltilmiş değerle yeniden koşar.
- `serbest_birak`: kayıt olduğu gibi doğru kabul edilir, karantinadan çıkar ve analize girer.
- `reddet`: kayıt kalıcı olarak analiz dışında kalır (ör. test kaydı, teyit edilmiş kopya).
"""

import csv
from dataclasses import dataclass
from pathlib import Path

ISLEMLER = ("duzelt", "serbest_birak", "reddet")
KOLONLAR = ("tablo", "kayit_id", "islem", "kolon", "yeni_deger", "karar_veren", "tarih", "gerekce")
DUZELTILEBILIR_KOLONLAR = {
    "is_emirleri": (
        "ekipman_id",
        "is_emri_tipi",
        "oncelik",
        "acilis_zamani",
        "baslama_zamani",
        "kapanis_zamani",
        "durus_suresi_dk",
        "iscilik_saat",
        "ekip",
        "durum",
    ),
}


@dataclass(frozen=True)
class Karar:
    tablo: str
    kayit_id: str
    islem: str
    kolon: str | None
    yeni_deger: str | None
    karar_veren: str
    tarih: str
    gerekce: str


class KararHatasi(ValueError):
    pass


def karar_olustur(satir: dict) -> Karar:
    """CSV satırını doğrular; geçersiz işlem ya da düzeltilemeyen kolon için `KararHatasi` verir."""
    karar = Karar(
        tablo=satir.get("tablo") or "",
        kayit_id=satir.get("kayit_id") or "",
        islem=satir.get("islem") or "",
        kolon=satir.get("kolon") or None,
        yeni_deger=satir.get("yeni_deger") or None,
        karar_veren=satir.get("karar_veren") or "",
        tarih=satir.get("tarih") or "",
        gerekce=satir.get("gerekce") or "",
    )
    if karar.islem not in ISLEMLER:
        raise KararHatasi(f"{karar.kayit_id}: bilinmeyen işlem {karar.islem!r}")
    if not karar.karar_veren:
        raise KararHatasi(f"{karar.kayit_id}: karar_veren boş olamaz")
    if karar.islem == "duzelt" and karar.kolon not in DUZELTILEBILIR_KOLONLAR.get(karar.tablo, ()):
        raise KararHatasi(f"{karar.kayit_id}: {karar.tablo}.{karar.kolon} elle düzeltilemez")
    return karar


def kararlari_oku(yol: Path | None) -> list[Karar]:
    """Karar dosyasını okur; dosya yoksa boş liste döner."""
    if not yol or not Path(yol).exists():
        return []
    with Path(yol).open(encoding="utf-8", newline="") as f:
        return [karar_olustur(r) for r in csv.DictReader(f)]
