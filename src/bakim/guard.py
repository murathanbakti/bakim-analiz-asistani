"""SQL güvenlik katmanı: agent'ın ürettiği sorgular veritabanına yalnızca buradan gider.

Katmanlar (dıştan içe):
1. `dogrula`: sqlglot ile AST kontrolü. Tek ifade, kök SELECT/WITH, yazma/DDL/PRAGMA yok,
   yalnızca izin listesindeki nesneler. CTE adı veritabanındaki hiçbir nesneyle çakışamaz ve bir
   ad yalnızca kendisini tanımlayan WITH'in kapsamında CTE sayılır. Gerekirse otomatik LIMIT eklenir.
2. `guvenli_baglanti`: `connect_readonly` (mode=ro + query_only, ATTACH sınırı 0, defensive mod)
   üstüne SQLite authorizer, tek bir değerin boyut sınırı ve kolon sınırı. AST katmanı atlatılsa bile
   yazma, ATTACH, PRAGMA, izin listesi dışındaki fonksiyonlar ve ham tablo okuması motor seviyesinde
   reddedilir. Authorizer bir CTE'yi aynı adlı view'dan ancak AST'nin verdiği CTE listesiyle ayırabilir;
   bu yüzden bağlantı tek başına hiçbir şey okuyamaz, sorgular yalnızca `calistir` ile çalışır.
3. `calistir`: zaman aşımı (progress handler), satır sınırı ve sonuç başına karakter bütçesi.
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

IC_TABLOLAR = frozenset(
    {"ariza_kodu_tahmin", "dq_duzeltme", "dq_karantina", "dq_bulgu", "v_mukerrer_is_emirleri"}
)

CTE_ICIN_YASAK_ONEKLER = ("sqlite_", "pragma_")

YASAK_FONKSIYONLAR = frozenset({"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"})

IZINLI_FONKSIYONLAR = frozenset(
    {
        "count", "sum", "total", "avg", "min", "max", "group_concat", "string_agg",
        "row_number", "rank", "dense_rank", "percent_rank", "cume_dist", "ntile",
        "lag", "lead", "first_value", "last_value", "nth_value",
        "abs", "round", "ceil", "ceiling", "floor", "sign", "sqrt", "power", "pow", "mod",
        "coalesce", "ifnull", "nullif", "iif", "if",
        "lower", "upper", "trim", "ltrim", "rtrim", "length", "substr", "substring", "instr",
        "like", "glob", "concat", "concat_ws",
        "date", "time", "datetime", "julianday", "strftime", "unixepoch",
        "typeof", "random",
    }
)

VARSAYILAN_LIMIT = 500
VARSAYILAN_ZAMAN_ASIMI_SN = 10.0
AZAMI_DEGER_UZUNLUGU = 10_000
AZAMI_KOLON = 64
AZAMI_SONUC_KARAKTER = 2_000_000
ILERLEME_ARALIGI = 1_000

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


def _gorunur_cte_adlari(dugum: exp.Expression) -> set[str]:
    """Düğümün bulunduğu yerden görünen CTE adları: yalnızca onu kapsayan sorguların WITH'leri."""
    adlar: set[str] = set()
    ebeveyn = dugum.parent
    while ebeveyn is not None:
        with_ = ebeveyn.args.get("with_") or ebeveyn.args.get("with")
        if isinstance(with_, exp.With):
            adlar.update(cte.alias_or_name.lower() for cte in with_.expressions)
        ebeveyn = ebeveyn.parent
    return adlar


def _denetle(
    sql: str, limit: int, nesne_adlari: frozenset[str] = frozenset()
) -> tuple[str, frozenset[str]]:
    """`dogrula`nın iç hali: çalıştırılacak SQL ile sorgudaki CTE adlarını döner.

    `nesne_adlari` veritabanındaki bütün tablo/view adlarıdır; CTE adları bunlarla çakışamaz.
    """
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
    cakisan_adlar = IZINLI_NESNELER | HAM_TABLOLAR | VIEW_ICI_BAGLAMLAR | IC_TABLOLAR | nesne_adlari
    for ad in cte_adlari:
        if ad in cakisan_adlar or ad.startswith(CTE_ICIN_YASAK_ONEKLER):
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
        if ad in cte_adlari and ad in _gorunur_cte_adlari(tablo):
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

    for in_dugumu in kok.find_all(exp.In):
        if in_dugumu.args.get("field") is not None:
            raise SorguReddedildi(
                "'x IN tablo_adi' sözdizimi kullanılamaz; bunun yerine 'x IN (SELECT kolon FROM nesne)' yazın."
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


def _yetkilendirici(
    cte_adlari: frozenset[str] = frozenset(), nesne_adlari: frozenset[str] = frozenset()
):
    """Sorgudaki CTE adlarını da tanıyan bir authorizer üretir.

    Gerçek bir tablo/view ile aynı adı taşıyan CTE adı tanınmaz; o ad her zaman gerçek nesne sayılır.
    """
    gercek_adlar = IZINLI_NESNELER | HAM_TABLOLAR | VIEW_ICI_BAGLAMLAR | IC_TABLOLAR | nesne_adlari
    yalniz_cte_adlari = frozenset(
        ad for ad in cte_adlari if ad not in gercek_adlar and not ad.startswith(CTE_ICIN_YASAK_ONEKLER)
    )

    def yetkilendir(eylem, arg1, arg2, db_adi, baglam):
        return _yetkilendir(eylem, arg1, arg2, db_adi, baglam, yalniz_cte_adlari, cte_adlari)

    return yetkilendir


def _yetkilendir(
    eylem: int,
    arg1: str | None,
    arg2: str | None,
    db_adi: str | None,
    baglam: str | None,
    yalniz_cte_adlari: frozenset[str] = frozenset(),
    cte_adlari: frozenset[str] = frozenset(),
) -> int:
    """SQLite authorizer: yalnızca okuma, izinli fonksiyon ve özyinelemeli CTE'ye izin verir."""
    if eylem == sqlite3.SQLITE_SELECT or eylem == sqlite3.SQLITE_RECURSIVE:
        return sqlite3.SQLITE_OK
    if eylem == sqlite3.SQLITE_FUNCTION:
        if (arg2 or "").lower() in IZINLI_FONKSIYONLAR:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if eylem == sqlite3.SQLITE_READ:
        if db_adi not in (None, "main"):
            return sqlite3.SQLITE_DENY
        tablo = (arg1 or "").lower()
        if tablo in IZINLI_NESNELER or tablo == "v_mukerrer_is_emirleri" or tablo in yalniz_cte_adlari:
            return sqlite3.SQLITE_OK
        baglam_adi = (baglam or "").lower()
        if (
            baglam_adi in VIEW_ICI_BAGLAMLAR
            and baglam_adi not in cte_adlari
            and not tablo.startswith("sqlite_")
        ):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def _kapali(eylem, arg1, arg2, db_adi, baglam) -> int:
    """Sorgu dışındaki varsayılan authorizer: hiçbir nesne okunamaz."""
    return sqlite3.SQLITE_DENY


def guvenli_baglanti(path: Path | None = None) -> sqlite3.Connection:
    """Salt-okunur bağlantı açar, değer ve kolon sınırlarını koyar; sorgular yalnızca `calistir` ile çalışır."""
    conn = connect_readonly(path)
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, AZAMI_DEGER_UZUNLUGU)
    conn.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, AZAMI_KOLON)
    conn.set_authorizer(_kapali)
    return conn


def _veritabani_nesneleri(conn: sqlite3.Connection) -> frozenset[str]:
    """Veritabanındaki bütün tablo ve view adları (CTE çakışma kontrolü için)."""
    conn.set_authorizer(None)
    try:
        satirlar = conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
        ).fetchall()
    finally:
        conn.set_authorizer(_kapali)
    return frozenset(str(ad).lower() for (ad,) in satirlar)


def calistir(
    conn: sqlite3.Connection,
    sql: str,
    max_satir: int = VARSAYILAN_LIMIT,
    zaman_asimi_sn: float = VARSAYILAN_ZAMAN_ASIMI_SN,
) -> SorguSonucu:
    """Sorguyu doğrular, zaman aşımıyla çalıştırır; en fazla `max_satir` satır ve `AZAMI_SONUC_KARAKTER` döner."""
    nesne_adlari = _veritabani_nesneleri(conn)
    calisacak_sql, cte_adlari = _denetle(sql, max_satir, nesne_adlari)

    conn.set_authorizer(_yetkilendirici(cte_adlari, nesne_adlari))
    bitis = time.monotonic() + zaman_asimi_sn
    conn.set_progress_handler(lambda: 1 if time.monotonic() > bitis else 0, ILERLEME_ARALIGI)
    baslangic = time.perf_counter()
    butce_doldu = False
    try:
        imlec = conn.execute(calisacak_sql)
        kolonlar = [d[0] for d in imlec.description or []]
        ham_satirlar = []
        karakter = 0
        for satir in imlec:
            karakter += sum(len(str(h)) for h in satir)
            if karakter > AZAMI_SONUC_KARAKTER:
                butce_doldu = True
                break
            ham_satirlar.append(satir)
            if len(ham_satirlar) > max_satir:
                break
    except sqlite3.DatabaseError as hata:
        mesaj = str(hata)
        if "interrupted" in mesaj.lower():
            raise SorguReddedildi(
                f"Sorgu {zaman_asimi_sn:g} saniyelik zaman aşımına uğradı; daha basit veya filtreli bir sorgu yazın."
            ) from hata
        fonksiyon = re.search(r"not authorized to use function: (\w+)", mesaj)
        if fonksiyon:
            raise SorguReddedildi(
                f"'{fonksiyon.group(1)}' fonksiyonu izinli değil. "
                f"İzinli fonksiyonlar: {', '.join(sorted(IZINLI_FONKSIYONLAR))}."
            ) from hata
        if "not authorized" in mesaj.lower() or "prohibited" in mesaj.lower():
            raise SorguReddedildi(
                "Veritabanı katmanı sorguyu reddetti (yetkisiz işlem veya izinli olmayan nesne)."
            ) from hata
        raise SorguReddedildi(f"SQLite hatası: {mesaj}") from hata
    finally:
        conn.set_progress_handler(None, 0)
        conn.set_authorizer(_kapali)
    sure_ms = (time.perf_counter() - baslangic) * 1000

    kirpildi = butce_doldu or len(ham_satirlar) > max_satir or (
        len(ham_satirlar) == max_satir and _otomatik_limitli(calisacak_sql, max_satir)
    )
    satirlar = [list(s) for s in ham_satirlar[:max_satir]]
    notlar = []
    if butce_doldu:
        notlar.append(
            f"Sonuç {AZAMI_SONUC_KARAKTER:,} karakter sınırına ulaştı; ilk {len(satirlar)} satır alındı.".replace(",", ".")
        )
    elif kirpildi:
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
