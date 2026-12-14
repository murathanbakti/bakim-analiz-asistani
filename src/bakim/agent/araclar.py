"""Modelin çağırabildiği araçların şemaları ve SQL çalıştıran araçların uygulaması."""

import json
import re
import sqlite3
from typing import Any

from bakim.contracts import QueryStep
from bakim.guard import IZINLI_NESNELER, SorguReddedildi, calistir

MODELE_DONEN_MAX_SATIR = 100
ADIMDA_SAKLANAN_MAX_SATIR = 500
MODELE_HUCRE_MAX_KARAKTER = 500
MODELE_OZET_MAX_KARAKTER = 20_000
KISALTMA = " … [kısaltıldı]"

SONUC_DURUMLARI = ["cevaplandi", "veri_yok", "kapsam_disi", "engellendi", "netlestirme_gerekli"]

SQL_CALISTIR = {
    "type": "function",
    "function": {
        "name": "sql_calistir",
        "description": (
            "Bakım veritabanında tek bir salt-okunur SQLite SELECT/WITH sorgusu çalıştırır ve sonucu döner. "
            "Yalnızca izinli view ve referans tabloları kullanılabilir. Hata olursa hata mesajı döner."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "Çalıştırılacak SQLite SELECT veya WITH sorgusu."},
                "amac": {"type": "string", "description": "Bu sorgunun neyi bulmak için çalıştırıldığı (kısa, Türkçe)."},
            },
            "required": ["sql", "amac"],
        },
    },
}

ORNEK_DEGERLER = {
    "type": "function",
    "function": {
        "name": "ornek_degerler",
        "description": (
            "Bir nesnenin bir kolonundaki farklı değerleri kayıt sayılarıyla (en sık 30) döner. "
            "Filtrede kullanılacak değerin tam yazımını öğrenmek için kullan."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "nesne": {"type": "string", "description": "Nesne adı, ör. v_is_emirleri."},
                "kolon": {"type": "string", "description": "Kolon adı, ör. hat."},
            },
            "required": ["nesne", "kolon"],
        },
    },
}

SONUC_VER = {
    "type": "function",
    "function": {
        "name": "sonuc_ver",
        "description": "Nihai cevabı bildirir ve görevi bitirir. Her soru bu araçla bitmelidir.",
        "parameters": {
            "type": "object",
            "properties": {
                "cevap": {
                    "type": "string",
                    "description": "Kullanıcıya gösterilecek Türkçe cevap. Sayılar sorgu sonuçlarından birebir alınmalı.",
                },
                "durum": {"type": "string", "enum": SONUC_DURUMLARI, "description": "Cevabın durumu."},
                "varsayimlar": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Kullanılan tanımlar ve varsayımlar; yoksa boş liste.",
                },
                "tablo_sorgu_no": {
                    "type": "integer",
                    "description": "Ana sonuç tablosu olarak gösterilecek sorgunun numarası (sql_calistir sonucundaki 'sorgu_no'). Yoksa 0.",
                },
                "tablo_basligi": {"type": "string", "description": "Ana tablonun başlığı. Tablo yoksa boş."},
            },
            "required": ["cevap", "durum", "varsayimlar"],
        },
    },
}

TUM_ARACLAR = [SQL_CALISTIR, ORNEK_DEGERLER, SONUC_VER]


def arguman_coz(ham: str | dict | None) -> dict[str, Any]:
    """Araç argümanlarını sözlüğe çevirir; bozuk JSON'da ValueError fırlatır."""
    if isinstance(ham, dict):
        return ham
    if not ham:
        return {}
    try:
        deger = json.loads(ham)
    except json.JSONDecodeError:
        kod_blogu = re.search(r"\{.*\}", ham, re.DOTALL)
        if not kod_blogu:
            raise ValueError("Araç argümanları geçerli JSON değil.")
        deger = json.loads(kod_blogu.group(0))
    if not isinstance(deger, dict):
        raise ValueError("Araç argümanları bir JSON nesnesi olmalı.")
    return deger


def _hucre(deger: Any) -> Any:
    if isinstance(deger, float):
        return round(deger, 4)
    if isinstance(deger, bytes):
        return "<ikili veri>"
    return deger


def sorgu_calistir(conn: sqlite3.Connection, sql: str, amac: str) -> QueryStep:
    """SQL'i guard üzerinden çalıştırır ve sonucu (veya hatayı) QueryStep olarak döner."""
    try:
        sonuc = calistir(conn, sql, max_satir=ADIMDA_SAKLANAN_MAX_SATIR)
    except SorguReddedildi as hata:
        return QueryStep(amac=amac, sql=sql, hata=str(hata))
    return QueryStep(
        amac=amac,
        sql=sonuc.sql,
        kolonlar=sonuc.kolonlar,
        satirlar=[[_hucre(h) for h in satir] for satir in sonuc.satirlar],
        satir_sayisi=sonuc.toplam_satir,
        sure_ms=sonuc.sure_ms,
    )


def ornek_deger_sql(nesne: str, kolon: str) -> str:
    """ornek_degerler aracının çalıştıracağı SQL'i üretir; ad doğrulaması yapar."""
    nesne = (nesne or "").strip().lower()
    kolon = (kolon or "").strip()
    if nesne not in IZINLI_NESNELER:
        raise SorguReddedildi(f"'{nesne}' izinli nesneler arasında değil: {', '.join(sorted(IZINLI_NESNELER))}.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", kolon):
        raise SorguReddedildi(f"Geçersiz kolon adı: '{kolon}'.")
    return (
        f"SELECT {kolon} AS deger, COUNT(*) AS kayit_sayisi FROM {nesne} "
        f"GROUP BY {kolon} ORDER BY kayit_sayisi DESC LIMIT 30"
    )


def _modele_hucre(deger: Any) -> Any:
    if isinstance(deger, str) and len(deger) > MODELE_HUCRE_MAX_KARAKTER:
        return deger[:MODELE_HUCRE_MAX_KARAKTER] + KISALTMA
    return deger


def modele_ozet(adim: QueryStep, sorgu_no: int) -> str:
    """Bir sorgu adımını modele dönecek kısa JSON metnine çevirir; çıktı `MODELE_OZET_MAX_KARAKTER` ile sınırlı."""
    if adim.hata:
        return json.dumps(
            {"sorgu_no": sorgu_no, "hata": adim.hata, "ipucu": "Sorguyu düzeltip tekrar dene."},
            ensure_ascii=False,
        )
    satirlar = [[_modele_hucre(h) for h in satir] for satir in adim.satirlar[:MODELE_DONEN_MAX_SATIR]]
    yanit: dict[str, Any] = {
        "sorgu_no": sorgu_no,
        "kolonlar": adim.kolonlar,
        "satirlar": satirlar,
        "satir_sayisi": adim.satir_sayisi,
    }
    if adim.satir_sayisi > len(satirlar):
        yanit["not"] = (
            f"Yalnızca ilk {len(satirlar)} satır gösterildi. Gerekirse sorguyu GROUP BY/ORDER BY/LIMIT ile daralt."
        )
    elif adim.satir_sayisi >= ADIMDA_SAKLANAN_MAX_SATIR:
        yanit["not"] = f"Sonuç {ADIMDA_SAKLANAN_MAX_SATIR} satırla sınırlandı."
    if adim.satir_sayisi == 0:
        yanit["not"] = "Sorgu hiç satır döndürmedi; filtre değerlerinin yazımını kontrol et."
    metin = json.dumps(yanit, ensure_ascii=False, default=str)
    while len(metin) > MODELE_OZET_MAX_KARAKTER and yanit["satirlar"]:
        yanit["satirlar"] = yanit["satirlar"][: len(yanit["satirlar"]) // 2]
        yanit["not"] = (
            f"Sonuç çok uzun olduğu için yalnızca ilk {len(yanit['satirlar'])} satır gösterildi. "
            "Sorguyu daha az kolon ve satır dönecek şekilde daralt."
        )
        metin = json.dumps(yanit, ensure_ascii=False, default=str)
    return metin[:MODELE_OZET_MAX_KARAKTER]
