"""Sürekli veri akışı için veri kalitesi hattı.

Kurallar `kurallar.yaml`'da bildirimseldir. Akış:
    alan = tam_veri(db) ya da parti(klasor, referans_db)
    sonuc = kontrol_et(alan, kararlar=kararlari_oku(KARARLAR_CSV))
    gecmise_yaz(sonuc, GECMIS_DB); rapor_yaz(sonuc, RAPOR_MD, GECMIS_DB)
    veritabanina_yaz(conn, sonuc)   # yalnızca build_db, tam kapsam
"""

from bakim.config import ROOT
from bakim.veri_kalitesi.calisma_alani import CalismaAlani, parti, parti_ekle, parti_oku, tam_veri
from bakim.veri_kalitesi.gecmis import gecmise_yaz
from bakim.veri_kalitesi.kararlar import Karar, kararlari_oku
from bakim.veri_kalitesi.katalog import Katalog, Kural, katalog_yukle
from bakim.veri_kalitesi.katman import veritabanina_yaz
from bakim.veri_kalitesi.motor import KontrolSonucu, kontrol_et
from bakim.veri_kalitesi.rapor import konsola_yaz, rapor_yaz

KALITE_DIZINI = ROOT / "data" / "kalite"
GECMIS_DB = KALITE_DIZINI / "kalite_gecmisi.db"
KARARLAR_CSV = KALITE_DIZINI / "kararlar.csv"
RAPOR_MD = ROOT / "reports" / "veri_kalitesi_raporu.md"
TAHMIN_CSV = ROOT / "outputs" / "ariza_kodu_tahminleri.csv"

__all__ = [
    "GECMIS_DB",
    "KARARLAR_CSV",
    "RAPOR_MD",
    "TAHMIN_CSV",
    "CalismaAlani",
    "Karar",
    "Katalog",
    "KontrolSonucu",
    "Kural",
    "gecmise_yaz",
    "kararlari_oku",
    "katalog_yukle",
    "konsola_yaz",
    "kontrol_et",
    "parti",
    "parti_ekle",
    "parti_oku",
    "rapor_yaz",
    "tam_veri",
    "veritabanina_yaz",
]
