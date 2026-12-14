"""Koşu geçmişi (data/kalite/kalite_gecmisi.db), kalite trendi ve alarmlar.

Geçmiş, analiz veritabanından ayrı tutulur; analiz veritabanı her derlemede baştan üretildiği hâlde
trend kaybolmaz.
"""

import sqlite3
from pathlib import Path

from bakim.config import ROOT
from bakim.veri_kalitesi.motor import KontrolSonucu


def goreli_kaynak(kaynak: str) -> str:
    """Kaynak yolunu repo köküne göre yazar; geçmişe makinedeki mutlak yol ve kullanıcı adı girmez."""
    yol = Path(kaynak)
    if not yol.is_absolute():
        return kaynak
    try:
        return yol.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return yol.name

SEMA = """
CREATE TABLE IF NOT EXISTS kosu (
  kosu_id TEXT PRIMARY KEY, zaman TEXT, kapsam TEXT, kaynak TEXT,
  katalog_versiyonu TEXT, katalog_ozeti TEXT,
  is_emri_sayisi INTEGER, parca_sayisi INTEGER,
  karantina INTEGER, isaretli INTEGER, duzeltme INTEGER, onay_kuyrugu INTEGER
);
CREATE TABLE IF NOT EXISTS kosu_kural (
  kosu_id TEXT, kural_id TEXT, siddet TEXT, ihlal INTEGER, oran REAL,
  PRIMARY KEY (kosu_id, kural_id)
);
CREATE TABLE IF NOT EXISTS kosu_bulgu (
  kosu_id TEXT, kural_id TEXT, siddet TEXT, tablo TEXT, kayit_id TEXT, satir INTEGER, detay TEXT
);
CREATE TABLE IF NOT EXISTS kosu_duzeltme (
  kosu_id TEXT, tablo TEXT, kayit_id TEXT, satir INTEGER, kolon TEXT,
  eski_deger TEXT, yeni_deger TEXT, kaynak TEXT, kural_id TEXT, karar_veren TEXT
);
CREATE TABLE IF NOT EXISTS kosu_alarm (
  kosu_id TEXT, kural_id TEXT, tur TEXT, mesaj TEXT
);
"""


def yuzde(oran: float) -> str:
    return f"%{oran * 100:.2f}".replace(".", ",")


def baglan(yol: Path) -> sqlite3.Connection:
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(yol)
    conn.executescript(SEMA)
    return conn


def onceki_oranlar(conn: sqlite3.Connection, kural_id: str, haric_kosu: str, adet: int) -> list[float]:
    """Kuralın son `adet` koşudaki ihlal oranları (en yeni önce)."""
    satirlar = conn.execute(
        "SELECT kk.oran FROM kosu_kural kk JOIN kosu k USING (kosu_id) "
        "WHERE kk.kural_id = ? AND kk.kosu_id <> ? ORDER BY k.zaman DESC, k.kosu_id DESC LIMIT ?",
        (kural_id, haric_kosu, adet),
    ).fetchall()
    return [r[0] for r in satirlar]


def alarmlari_hesapla(conn: sqlite3.Connection, sonuc: KontrolSonucu) -> list[dict]:
    """Kural başına en fazla bir alarm üretir, yeni görülen karantina ihlallerini tek alarmda toplar.

    - `esik`: oran, kuralın `alarm_esigi` değerini aşıyor.
    - `trend`: oran, son koşuların ortalamasının `trend_katsayisi` katından büyük ve ihlal >= `en_az_ihlal`.
    - `yeni_hata_turu`: son koşularda hiç görülmeyen karantina ihlalleri.
    """
    ayar = sonuc.katalog.alarm
    katsayi = float(ayar.get("trend_katsayisi", 2.0))
    en_az = int(ayar.get("en_az_ihlal", 3))
    pencere = int(ayar.get("karsilastirilan_kosu", 5))
    alarmlar, yeniler = [], []
    for ks in sonuc.kural_sonuclari:
        kural = ks.kural
        if ks.ihlal == 0 or not kural.alarm:
            continue
        tur, mesajlar = None, []
        if kural.alarm_esigi is not None and ks.oran > kural.alarm_esigi:
            tur = "esik"
            mesajlar.append(f"eşik {yuzde(kural.alarm_esigi)}")
        gecmis = onceki_oranlar(conn, kural.id, sonuc.kosu_id, pencere)
        ortalama = sum(gecmis) / len(gecmis) if gecmis else None
        if ortalama == 0 and kural.siddet == "karantina":
            yeniler.append(f"{kural.id} ({ks.ihlal})")
        elif ortalama and ks.ihlal >= en_az and ks.oran > katsayi * ortalama:
            tur = tur or "trend"
            mesajlar.append(f"son {len(gecmis)} koşunun ortalaması {yuzde(ortalama)}")
        if tur:
            alarmlar.append({"kural_id": kural.id, "tur": tur, "mesaj": f"bu koşu {yuzde(ks.oran)}; " + "; ".join(mesajlar)})
    if yeniler:
        alarmlar.append({
            "kural_id": "*", "tur": "yeni_hata_turu",
            "mesaj": f"Son koşularda görülmeyen karantina ihlalleri: {', '.join(yeniler)}",
        })
    return alarmlar


def gecmise_yaz(sonuc: KontrolSonucu, yol: Path) -> list[dict]:
    """Koşuyu geçmişe yazar, alarmları hesaplayıp `sonuc.alarmlar`a koyar ve döndürür."""
    conn = baglan(yol)
    try:
        sonuc.alarmlar = alarmlari_hesapla(conn, sonuc)
        conn.execute(
            "INSERT INTO kosu VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sonuc.kosu_id, sonuc.zaman, sonuc.kapsam, goreli_kaynak(sonuc.kaynak),
                sonuc.katalog.versiyon, sonuc.katalog.ozet,
                sonuc.satir_sayilari["is_emirleri"], sonuc.satir_sayilari["parca_kullanim"],
                len([k for k in sonuc.karantina if k.durum != "serbest"]),
                sonuc.isaretli_kayit_sayisi(), len(sonuc.duzeltmeler), len(sonuc.onay_kuyrugu),
            ),
        )
        conn.executemany(
            "INSERT INTO kosu_kural VALUES (?, ?, ?, ?, ?)",
            [(sonuc.kosu_id, s.kural.id, s.kural.siddet, s.ihlal, s.oran) for s in sonuc.kural_sonuclari],
        )
        conn.executemany(
            "INSERT INTO kosu_bulgu VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(sonuc.kosu_id, b.kural_id, b.siddet, b.tablo, b.kayit_id, b.satir, b.detay) for b in sonuc.bulgular],
        )
        conn.executemany(
            "INSERT INTO kosu_duzeltme VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (sonuc.kosu_id, d.tablo, d.kayit_id, d.satir, d.kolon, d.eski_deger, d.yeni_deger,
                 d.kaynak, d.kural_id, d.karar_veren)
                for d in sonuc.duzeltmeler
            ],
        )
        conn.executemany(
            "INSERT INTO kosu_alarm VALUES (?, ?, ?, ?)",
            [(sonuc.kosu_id, a["kural_id"], a["tur"], a["mesaj"]) for a in sonuc.alarmlar],
        )
        conn.commit()
    finally:
        conn.close()
    return sonuc.alarmlar


def trend(yol: Path, kural_idleri: list[str], adet: int = 8) -> list[dict]:
    """Son koşuların özetini ve seçili kuralların oranlarını döndürür (en eski önce)."""
    if not Path(yol).exists():
        return []
    conn = baglan(yol)
    try:
        kosular = conn.execute(
            "SELECT kosu_id, zaman, kapsam, is_emri_sayisi, karantina, isaretli, duzeltme "
            "FROM kosu ORDER BY zaman DESC, kosu_id DESC LIMIT ?",
            (adet,),
        ).fetchall()
        sonuc = []
        for kosu_id, zaman, kapsam, n, karantina, isaretli, duzeltme in reversed(kosular):
            oranlar = dict(conn.execute(
                f"SELECT kural_id, oran FROM kosu_kural WHERE kosu_id = ? AND kural_id IN "
                f"({', '.join('?' for _ in kural_idleri)})",
                (kosu_id, *kural_idleri),
            ).fetchall())
            sonuc.append({
                "kosu_id": kosu_id, "zaman": zaman, "kapsam": kapsam, "is_emri_sayisi": n,
                "karantina": karantina, "isaretli": isaretli, "duzeltme": duzeltme, "oranlar": oranlar,
            })
        return sonuc
    finally:
        conn.close()
