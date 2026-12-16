"""Semantik katman: test edilmiş metrik tanımları ve analizler, agent'a araç olarak sunulur.

Her araç `(conn, argumanlar) -> list[QueryStep]` imzasındadır; geçersiz parametrede `ParametreHatasi` fırlatır.
"""

from bakim.semantik.analizler import artis_testi, odak_adaylari, stok_durumu
from bakim.semantik.metrikler import BOYUTLAR, FILTRELER, KIRILIMLAR, METRIKLER, ParametreHatasi, metrik_hesapla
from bakim.semantik.varliklar import varlik_bul

ARACLAR = {
    "metrik_hesapla": metrik_hesapla,
    "artis_testi": artis_testi,
    "odak_adaylari": odak_adaylari,
    "stok_durumu": stok_durumu,
    "varlik_bul": varlik_bul,
}

__all__ = ["ARACLAR", "BOYUTLAR", "FILTRELER", "KIRILIMLAR", "METRIKLER", "ParametreHatasi", "artis_testi",
           "metrik_hesapla", "odak_adaylari", "stok_durumu", "varlik_bul"]
