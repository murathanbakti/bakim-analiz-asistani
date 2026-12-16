"""Koşu geçmişi (data/kalite/kalite_gecmisi.db), kalite trendi ve alarmlar.

Geçmiş, analiz veritabanından ayrı tutulur; analiz veritabanı her derlemede baştan üretildiği hâlde
trend kaybolmaz.
"""

import sqlite3
from pathlib import Path

from bakim.config import ROOT
from bakim.semantik.analizler import ANLAMLILIK, bh, binom_ust_kuyruk
from bakim.veri_kalitesi.katalog import Kural
from bakim.veri_kalitesi.motor import KontrolSonucu

SAYI_KOLONU = {"is_emirleri": "is_emri_sayisi", "parca_kullanim": "parca_sayisi"}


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
  kosu_id TEXT, kural_id TEXT, siddet TEXT, ihlal INTEGER, oran REAL, payda INTEGER,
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
    if "payda" not in {r[1] for r in conn.execute("PRAGMA table_info(kosu_kural)")}:
        conn.execute("ALTER TABLE kosu_kural ADD COLUMN payda INTEGER")
    return conn


def onceki_toplam(conn: sqlite3.Connection, kural: Kural, haric_kosu: str) -> tuple[int, int]:
    """Kuralın önceki bütün koşulardaki toplam ihlali ve kontrol edilen kayıt sayısı.

    `payda` kolonu eklenmeden önceki satırlarda kayıt sayısı koşunun tablo satır sayısından alınır.
    """
    sayi = SAYI_KOLONU[kural.tablo]
    return conn.execute(
        f"SELECT COALESCE(SUM(kk.ihlal), 0), COALESCE(SUM(COALESCE(kk.payda, k.{sayi})), 0) "
        "FROM kosu_kural kk JOIN kosu k USING (kosu_id) WHERE kk.kural_id = ? AND kk.kosu_id <> ?",
        (kural.id, haric_kosu),
    ).fetchone()


def artis_p(ihlal: int, payda: int, onceki_oran: float) -> float:
    """Tek yönlü binom testi: P(X ≥ ihlal), X ~ Binom(payda, onceki_oran)."""
    if onceki_oran <= 0:
        return 0.0
    if onceki_oran >= 1:
        return 1.0
    return binom_ust_kuyruk(ihlal, payda, onceki_oran)


def alarmlari_hesapla(conn: sqlite3.Connection, sonuc: KontrolSonucu) -> list[dict]:
    """Kural başına en fazla bir alarm üretir, geçmişte görülmeyen karantina ihlallerini tek alarmda toplar.

    - `artis`: bu koşunun ihlal oranı önceki koşuların toplam oranından anlamlı yüksek. Tek yönlü binom testi,
      kurallar arasında Benjamini-Hochberg düzeltmesi; q < ANLAMLILIK. Geçmişi olmayan kural test edilmez.
    - `yeni_hata_turu`: geçmişte hiç görülmeyen karantina ihlalleri.
    """
    adaylar, yeniler = [], []
    for ks in sonuc.kural_sonuclari:
        if ks.ihlal == 0 or not ks.kural.alarm:
            continue
        onceki_ihlal, onceki_payda = onceki_toplam(conn, ks.kural, sonuc.kosu_id)
        if onceki_payda == 0:
            continue
        if onceki_ihlal == 0 and ks.kural.siddet == "karantina":
            yeniler.append(f"{ks.kural.id} ({ks.ihlal})")
        else:
            adaylar.append((ks, onceki_ihlal, onceki_payda))
    q_degerleri = bh([artis_p(ks.ihlal, ks.payda, i / n) for ks, i, n in adaylar])
    alarmlar = []
    for (ks, i, n), q in zip(adaylar, q_degerleri):
        if q < ANLAMLILIK:
            q_metin = f"{q:.3g}".replace(".", ",")
            mesaj = f"bu koşu {yuzde(ks.oran)} ({ks.ihlal}/{ks.payda}); önceki koşular {yuzde(i / n)} ({i}/{n}); q = {q_metin}"
            alarmlar.append({"kural_id": ks.kural.id, "tur": "artis", "mesaj": mesaj})
    if yeniler:
        alarmlar.append({
            "kural_id": "*", "tur": "yeni_hata_turu",
            "mesaj": f"Geçmiş koşularda görülmeyen karantina ihlalleri: {', '.join(yeniler)}",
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
            "INSERT INTO kosu_kural (kosu_id, kural_id, siddet, ihlal, oran, payda) VALUES (?, ?, ?, ?, ?, ?)",
            [(sonuc.kosu_id, s.kural.id, s.kural.siddet, s.ihlal, s.oran, s.payda) for s in sonuc.kural_sonuclari],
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
