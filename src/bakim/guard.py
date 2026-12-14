"""SQL güvenlik katmanı: agent'ın ürettiği sorgular veritabanına yalnızca buradan gider.

Katmanlar (dıştan içe):
1. `dogrula`: sqlglot ile AST kontrolü. Tek ifade, kök SELECT/WITH, yazma/DDL/PRAGMA yok,
   yalnızca izin listesindeki nesneler. Gerekirse otomatik LIMIT eklenir.
2. `guvenli_baglanti`: `connect_readonly` (mode=ro + query_only) üstüne SQLite authorizer.
   AST katmanı atlatılsa bile yazma, ATTACH, PRAGMA ve ham tablo okuması motor seviyesinde reddedilir.
3. `calistir`: zaman aşımı (progress handler) ve modele dönen satır sınırı.
"""

import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError, TokenError

from bakim.db import connect_readonly

IZINLI_NESNELER = frozenset(
    {
        "v_is_emirleri",
        "v_parca_kullanim",
        "v_ekipman",
        "v_veri_kalitesi",
        "ariza_kodlari",
        "malzemeler",
        "meta",
    }
)

HAM_TABLOLAR = frozenset({"is_emirleri", "parca_kullanim", "ekipman"})

VIEW_ICI_BAGLAMLAR = frozenset(
    {
        "v_is_emirleri",
        "v_parca_kullanim",
        "v_ekipman",
        "v_veri_kalitesi",
        "v_mukerrer_is_emirleri",
        "base",
    }
)

YASAK_FONKSIYONLAR = frozenset({"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"})

VARSAYILAN_LIMIT = 500
VARSAYILAN_ZAMAN_ASIMI_SN = 10.0

_YASAK_DUGUMLER = tuple(
    getattr(exp, ad)
    for ad in (
        "Insert",
        "Update",
        "Delete",
        "Merge",
        "Drop",
        "Create",
        "Alter",
        "TruncateTable",
        "Command",
        "Pragma",
        "Attach",
        "Detach",
        "Set",
        "Transaction",
        "Commit",
        "Rollback",
        "Into",
    )
    if hasattr(exp, ad)
)


class SorguReddedildi(Exception):
    """Sorgu güvenlik kontrolünden geçemedi. Mesaj Türkçedir ve modele aynen döner."""


@dataclass
class SorguSonucu:
    sql: str
    kolonlar: list[str]
    satirlar: list[list[Any]]
    toplam_satir: int
    kirpildi: bool
    sure_ms: float
    notlar: list[str] = field(default_factory=list)


def dogrula(sql: str, limit: int = VARSAYILAN_LIMIT) -> str:
    """Sorguyu AST üzerinden denetler; çalıştırılacak SQL metnini döner.

    Geçersizse `SorguReddedildi` fırlatır.
    """
    return _denetle(sql, limit)[0]


def _denetle(sql: str, limit: int) -> tuple[str, frozenset[str]]:
    """`dogrula`nın iç hali: çalıştırılacak SQL ile sorgudaki CTE adlarını döner."""
    metin = (sql or "").strip()
    if not metin:
        raise SorguReddedildi("Boş sorgu gönderildi.")

    try:
        ifadeler = [i for i in sqlglot.parse(metin, dialect="sqlite") if i is not None]
    except (ParseError, TokenError) as hata:
        ilk_satir = str(hata).splitlines()[0] if str(hata) else "bilinmeyen hata"
        raise SorguReddedildi(f"SQL ayrıştırılamadı: {ilk_satir}") from hata

    if len(ifadeler) != 1:
        raise SorguReddedildi(
            f"Tek seferde yalnızca bir SQL ifadesi çalıştırılabilir; {len(ifadeler)} ifade bulundu."
        )
    kok = ifadeler[0]

    if not isinstance(kok, exp.Query):
        raise SorguReddedildi(
            f"Yalnızca SELECT/WITH sorguları çalıştırılabilir; '{kok.key.upper()}' ifadesi reddedildi. "
            "Bu asistan veriyi değiştiremez."
        )

    for dugum in kok.walk():
        if isinstance(dugum, _YASAK_DUGUMLER):
            raise SorguReddedildi(
                f"Sorgu içinde izin verilmeyen bir işlem var ({dugum.key.upper()}). "
                "Yalnızca okuma yapılabilir; yazma, şema değişikliği ve PRAGMA reddedilir."
            )

    cte_adlari = frozenset(cte.alias_or_name.lower() for cte in kok.find_all(exp.CTE))
    for ad in cte_adlari:
        if ad in IZINLI_NESNELER | HAM_TABLOLAR | VIEW_ICI_BAGLAMLAR or ad.startswith("sqlite_"):
            raise SorguReddedildi(
                f"CTE adı '{ad}' mevcut bir tablo/view adıyla çakışıyor; farklı bir ad kullanın."
            )

    for tablo in kok.find_all(exp.Table):
        ad = (tablo.name or "").lower()
        if not ad:
            raise SorguReddedildi(
                f"'{tablo.sql(dialect='sqlite')}' sorgulanabilir bir nesne değil. "
                f"İzinli nesneler: {', '.join(sorted(IZINLI_NESNELER))}."
            )
        if tablo.args.get("db") or tablo.args.get("catalog"):
            raise SorguReddedildi(
                f"Şema/veritabanı öneki kullanılamaz ('{tablo.sql(dialect='sqlite')}'); veritabanı SQLite'tır, "
                f"information_schema yoktur. Yalnızca şu nesneleri adıyla kullanın: {', '.join(sorted(IZINLI_NESNELER))}."
            )
        if ad in cte_adlari:
            continue
        if ad in HAM_TABLOLAR:
            raise SorguReddedildi(
                f"Ham '{ad}' tablosuna erişim kapalı (mükerrer ve tutarsız kayıtlar içerir). "
                f"Bunun yerine temiz view'ı kullanın: v_{ad}."
            )
        if ad not in IZINLI_NESNELER:
            raise SorguReddedildi(
                f"'{ad}' sorgulanabilir nesneler arasında değil. "
                f"İzinli nesneler: {', '.join(sorted(IZINLI_NESNELER))}."
            )

    for fonksiyon in kok.find_all(exp.Anonymous):
        if str(fonksiyon.name).lower() in YASAK_FONKSIYONLAR:
            raise SorguReddedildi(f"'{fonksiyon.name}' fonksiyonu kullanılamaz.")

    metin = re.sub(r"(;\s*)+$", "", metin).rstrip()
    if kok.args.get("limit") is None:
        metin = f"SELECT * FROM (\n{metin}\n) LIMIT {limit}"
    return metin, cte_adlari


def _otomatik_limitli(sql: str, limit: int) -> bool:
    return sql.startswith("SELECT * FROM (\n") and sql.endswith(f"\n) LIMIT {limit}")


def _yetkilendirici(cte_adlari: frozenset[str] = frozenset()):
    """Sorgudaki CTE adlarını da tanıyan bir authorizer üretir."""

    def yetkilendir(eylem, arg1, arg2, db_adi, baglam):
        return _yetkilendir(eylem, arg1, arg2, db_adi, baglam, cte_adlari)

    return yetkilendir


def _yetkilendir(
    eylem: int,
    arg1: str | None,
    arg2: str | None,
    db_adi: str | None,
    baglam: str | None,
    cte_adlari: frozenset[str] = frozenset(),
) -> int:
    """SQLite authorizer: yalnızca okuma, izinli fonksiyon ve özyinelemeli CTE'ye izin verir."""
    if eylem == sqlite3.SQLITE_SELECT or eylem == sqlite3.SQLITE_RECURSIVE:
        return sqlite3.SQLITE_OK
    if eylem == sqlite3.SQLITE_FUNCTION:
        if (arg2 or "").lower() in YASAK_FONKSIYONLAR:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    if eylem == sqlite3.SQLITE_READ:
        if db_adi not in (None, "main"):
            return sqlite3.SQLITE_DENY
        tablo = (arg1 or "").lower()
        if tablo in IZINLI_NESNELER or tablo == "v_mukerrer_is_emirleri" or tablo in cte_adlari:
            return sqlite3.SQLITE_OK
        if baglam and baglam.lower() in VIEW_ICI_BAGLAMLAR and not tablo.startswith("sqlite_"):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def guvenli_baglanti(path: Path | None = None) -> sqlite3.Connection:
    """Salt-okunur bağlantı açar ve authorizer'ı kurar."""
    conn = connect_readonly(path)
    conn.set_authorizer(_yetkilendirici())
    return conn


def calistir(
    conn: sqlite3.Connection,
    sql: str,
    max_satir: int = VARSAYILAN_LIMIT,
    zaman_asimi_sn: float = VARSAYILAN_ZAMAN_ASIMI_SN,
) -> SorguSonucu:
    """Sorguyu doğrular, zaman aşımıyla çalıştırır ve en fazla `max_satir` satır döner."""
    calisacak_sql, cte_adlari = _denetle(sql, max_satir)

    conn.set_authorizer(_yetkilendirici(cte_adlari))
    bitis = time.monotonic() + zaman_asimi_sn
    conn.set_progress_handler(lambda: 1 if time.monotonic() > bitis else 0, 10_000)
    baslangic = time.perf_counter()
    try:
        imlec = conn.execute(calisacak_sql)
        kolonlar = [d[0] for d in imlec.description or []]
        ham_satirlar = imlec.fetchmany(max_satir + 1)
    except sqlite3.DatabaseError as hata:
        mesaj = str(hata)
        if "interrupted" in mesaj.lower():
            raise SorguReddedildi(
                f"Sorgu {zaman_asimi_sn:g} saniyelik zaman aşımına uğradı; daha basit veya filtreli bir sorgu yazın."
            ) from hata
        if "not authorized" in mesaj.lower() or "prohibited" in mesaj.lower():
            raise SorguReddedildi(
                "Veritabanı katmanı sorguyu reddetti (yetkisiz işlem veya izinli olmayan nesne)."
            ) from hata
        raise SorguReddedildi(f"SQLite hatası: {mesaj}") from hata
    finally:
        conn.set_progress_handler(None, 0)
        conn.set_authorizer(_yetkilendirici())
    sure_ms = (time.perf_counter() - baslangic) * 1000

    kirpildi = len(ham_satirlar) > max_satir or (
        len(ham_satirlar) == max_satir and _otomatik_limitli(calisacak_sql, max_satir)
    )
    satirlar = [list(s) for s in ham_satirlar[:max_satir]]
    notlar = []
    if kirpildi:
        notlar.append(f"Sonuç {max_satir} satırla sınırlandı; daha fazla satır var.")
    return SorguSonucu(
        sql=calisacak_sql,
        kolonlar=kolonlar,
        satirlar=satirlar,
        toplam_satir=len(satirlar),
        kirpildi=kirpildi,
        sure_ms=round(sure_ms, 1),
        notlar=notlar,
    )
