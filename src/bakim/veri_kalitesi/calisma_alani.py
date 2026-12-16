"""Kuralların koştuğu bellek içi SQLite çalışma alanı.

Kaynak veritabanı yalnızca okunur. Kontrol edilen kayıtlar bellekteki `is_emirleri` ve
`parca_kullanim` tablolarına kopyalanır; otomatik ve elle düzeltmeler yalnızca bu kopyaya uygulanır.

İki kapsam vardır:
- `tam`: veritabanındaki bütün kayıtlar kontrol edilir; `_satir` kaynak tablodaki rowid'dir.
- `parti`: yeni gelen bir parti (CSV klasörü ya da SQLite dosyası) kontrol edilir; mevcut kayıtlar
  `onceki` olarak tekillik ve mükerrerlik kontrollerine katılır; `_satir` partideki satır sırasıdır.
"""

import csv
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from bakim.db import salt_okunur_uri, sertlestir

SEMA = {
    "is_emirleri": [
        ("is_emri_id", "TEXT"),
        ("ekipman_id", "TEXT"),
        ("is_emri_tipi", "TEXT"),
        ("ariza_kodu", "TEXT"),
        ("oncelik", "INTEGER"),
        ("acilis_zamani", "TEXT"),
        ("baslama_zamani", "TEXT"),
        ("kapanis_zamani", "TEXT"),
        ("durus_suresi_dk", "INTEGER"),
        ("iscilik_saat", "REAL"),
        ("ekip", "TEXT"),
        ("durum", "TEXT"),
        ("aciklama", "TEXT"),
    ],
    "parca_kullanim": [
        ("kullanim_id", "TEXT"),
        ("is_emri_id", "TEXT"),
        ("malzeme_kodu", "TEXT"),
        ("adet", "INTEGER"),
    ],
}
REFERANS_TABLOLARI = ("ekipman", "malzemeler", "ariza_kodlari")


@dataclass
class CalismaAlani:
    conn: sqlite3.Connection
    kapsam: str
    kaynak: str

    def satir_sayisi(self, tablo: str) -> int:
        return self.conn.execute(f"SELECT COUNT(*) FROM {tablo}").fetchone()[0]

    def kapat(self) -> None:
        self.conn.close()


def kolonlar(tablo: str) -> list[str]:
    return [ad for ad, _ in SEMA[tablo]]


def _tablolari_olustur(conn: sqlite3.Connection) -> None:
    for tablo, sema in SEMA.items():
        tanim = ", ".join(f"{ad} {tip}" for ad, tip in sema)
        conn.execute(f"CREATE TABLE {tablo} (_satir INTEGER, {tanim})")
        conn.execute(f"CREATE TABLE onceki_{tablo} (_satir INTEGER, {tanim})")
        liste = ", ".join(kolonlar(tablo))
        conn.execute(
            f"CREATE VIEW tum_{tablo} AS "
            f"SELECT _satir, {liste}, 'onceki' AS _kaynak FROM onceki_{tablo} "
            f"UNION ALL SELECT _satir, {liste}, 'kontrol' AS _kaynak FROM {tablo}"
        )


def _referanslari_kopyala(conn: sqlite3.Connection) -> None:
    for tablo in REFERANS_TABLOLARI:
        conn.execute(f"CREATE TABLE {tablo} AS SELECT * FROM kaynak.{tablo}")
    conn.execute(
        "CREATE TABLE ariza_kodu_tahmin "
        "(is_emri_id TEXT, tahmin_edilen_kod TEXT, guven_skoru REAL, yontem TEXT, insan_onayi INTEGER)"
    )
    mevcut = {r[1] for r in conn.execute("PRAGMA kaynak.table_info(ariza_kodu_tahmin)")}
    if mevcut:
        onay = "insan_onayi" if "insan_onayi" in mevcut else "1"
        conn.execute(
            f"INSERT INTO ariza_kodu_tahmin SELECT is_emri_id, tahmin_edilen_kod, guven_skoru, yontem, {onay} "
            "FROM kaynak.ariza_kodu_tahmin"
        )


def _onay_gerekli(deger: str | None) -> int:
    return 0 if str(deger).strip().lower() in ("false", "0") else 1


def _tahminleri_yukle(conn: sqlite3.Connection, tahmin_csv: Path | None) -> None:
    dolu = conn.execute("SELECT COUNT(*) FROM ariza_kodu_tahmin").fetchone()[0]
    if dolu or not tahmin_csv or not Path(tahmin_csv).exists():
        return
    with Path(tahmin_csv).open(encoding="utf-8") as f:
        satirlar = [
            (r["is_emri_id"], r["tahmin_edilen_kod"], float(r["guven_skoru"] or 0), r.get("yontem"),
             _onay_gerekli(r.get("insan_onayi")))
            for r in csv.DictReader(f)
        ]
    conn.executemany("INSERT INTO ariza_kodu_tahmin VALUES (?, ?, ?, ?, ?)", satirlar)


def _baglan(referans_db: Path, tahmin_csv: Path | None) -> sqlite3.Connection:
    yol = Path(referans_db)
    if not yol.exists():
        raise FileNotFoundError(yol)
    conn = sqlite3.connect(":memory:", uri=True)
    conn.execute("ATTACH DATABASE ? AS kaynak", (salt_okunur_uri(yol),))
    _referanslari_kopyala(conn)
    _tahminleri_yukle(conn, tahmin_csv)
    _tablolari_olustur(conn)
    return conn


def _kaynaktan_kopyala(conn: sqlite3.Connection, hedef: str) -> None:
    tablo = hedef.removeprefix("onceki_")
    liste = ", ".join(kolonlar(tablo))
    conn.execute(f"INSERT INTO {hedef} (_satir, {liste}) SELECT rowid, {liste} FROM kaynak.{tablo}")


def tam_veri(veritabani: Path, tahmin_csv: Path | None = None) -> CalismaAlani:
    """Veritabanındaki bütün iş emri ve parça kayıtlarını kontrol için hazırlar."""
    conn = _baglan(veritabani, tahmin_csv)
    for tablo in SEMA:
        _kaynaktan_kopyala(conn, tablo)
    conn.commit()
    conn.execute("DETACH DATABASE kaynak")
    return CalismaAlani(conn=conn, kapsam="tam", kaynak=str(veritabani))


def _bos_ise_none(deger):
    if isinstance(deger, str) and deger.strip() == "":
        return None
    return deger


class GuvenilmeyenParti(ValueError):
    """Parti SQLite dosyası güvenlik kontrollerinden geçemedi."""


AZAMI_PARTI_BAYT = 200 * 1024 * 1024


def _parti_sqlite_ac(yol: Path) -> sqlite3.Connection:
    """Dışarıdan gelen parti SQLite dosyasını sertleştirilmiş, salt okunur bağlantıyla açar."""
    if yol.stat().st_size > AZAMI_PARTI_BAYT:
        raise GuvenilmeyenParti(f"{yol.name} {AZAMI_PARTI_BAYT // (1024 * 1024)} MB sınırını aşıyor.")
    conn = sertlestir(sqlite3.connect(salt_okunur_uri(yol), uri=True))
    conn.row_factory = sqlite3.Row
    try:
        if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise GuvenilmeyenParti(f"{yol.name} bütünlük kontrolünden geçmedi.")
        for tablo in SEMA:
            for kolon in conn.execute("SELECT name, hidden FROM pragma_table_xinfo(?)", (tablo,)):
                if kolon["hidden"] in (2, 3):
                    raise GuvenilmeyenParti(f"{yol.name}: {tablo}.{kolon['name']} üretilmiş kolon; kabul edilmez.")
    except BaseException:
        conn.close()
        raise
    return conn


def parti_oku(parti_yolu: Path) -> dict[str, list[dict]]:
    """Partiyi okur: `is_emirleri.csv` / `parca_kullanim.csv` içeren klasör ya da aynı tabloları içeren SQLite."""
    yol = Path(parti_yolu)
    sonuc: dict[str, list[dict]] = {tablo: [] for tablo in SEMA}
    if yol.is_dir():
        for tablo in SEMA:
            dosya = yol / f"{tablo}.csv"
            if dosya.exists():
                with dosya.open(encoding="utf-8", newline="") as f:
                    sonuc[tablo] = [
                        {k: _bos_ise_none(r.get(k)) for k in kolonlar(tablo)} for r in csv.DictReader(f)
                    ]
        return sonuc
    conn = _parti_sqlite_ac(yol)
    try:
        mevcut = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for tablo in SEMA:
            if tablo in mevcut:
                satirlar = conn.execute(f"SELECT * FROM {tablo} ORDER BY rowid")
                sonuc[tablo] = [{k: _bos_ise_none(r[k]) for k in kolonlar(tablo)} for r in satirlar]
    finally:
        conn.close()
    return sonuc


def parti_ekle(conn: sqlite3.Connection, parti_yolu: Path) -> dict[str, int]:
    """Partinin ham satırlarını olduğu gibi `conn`'daki `is_emirleri` / `parca_kullanim` tablolarına ekler.

    build_db bunu yalnızca analiz kopyasında kullanır; data/raw değişmez.
    """
    eklenen = {}
    for tablo, satirlar in parti_oku(parti_yolu).items():
        liste = kolonlar(tablo)
        conn.executemany(
            f"INSERT INTO {tablo} ({', '.join(liste)}) VALUES ({', '.join('?' for _ in liste)})",
            [tuple(s[k] for k in liste) for s in satirlar],
        )
        eklenen[tablo] = len(satirlar)
    return eklenen


def parti(parti_yolu: Path, referans_db: Path, tahmin_csv: Path | None = None) -> CalismaAlani:
    """Yeni partiyi kontrol için hazırlar; referans veritabanındaki kayıtlar `onceki` olur."""
    conn = _baglan(referans_db, tahmin_csv)
    for tablo in SEMA:
        _kaynaktan_kopyala(conn, f"onceki_{tablo}")
    conn.commit()
    conn.execute("DETACH DATABASE kaynak")
    parti_ekle(conn, parti_yolu)
    for tablo in SEMA:
        conn.execute(f"UPDATE {tablo} SET _satir = rowid")
    return CalismaAlani(conn=conn, kapsam="parti", kaynak=str(parti_yolu))
