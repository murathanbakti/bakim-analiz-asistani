"""Kural kataloğunu (kurallar.yaml) okur, doğrular ve her kuralı tek bir SQL sorgusuna çevirir.

Her kural sorgusu üç kolon döndürür: `_satir` (kontrol edilen tablodaki satır), `kayit_id` ve `detay`.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

VARSAYILAN_KATALOG = Path(__file__).with_name("kurallar.yaml")

SIDDETLER = ("otomatik_duzelt", "karantina", "isaretle")
TIPLER = ("normalize", "zorunlu", "izinli_degerler", "referans", "aralik", "tarih_bicimi", "sql")
TABLO_ANAHTARI = {"is_emirleri": "is_emri_id", "parca_kullanim": "kullanim_id"}
TARIH_BICIMI = "%Y-%m-%d %H:%M"


@dataclass(frozen=True)
class Kural:
    id: str
    aciklama: str
    tablo: str
    tip: str
    siddet: str
    ele_alis: str
    sql: str
    kolon: str | None = None
    degerler: tuple = ()
    kuyruk: str | None = None
    alarm_esigi: float | None = None
    alarm: bool = True


@dataclass(frozen=True)
class Katalog:
    versiyon: str
    ozet: str
    kurallar: tuple[Kural, ...]
    alarm: dict
    ariza_kodu_guven_esigi: float

    def siddete_gore(self, siddet: str) -> list[Kural]:
        return [k for k in self.kurallar if k.siddet == siddet]

    def kural(self, kural_id: str) -> Kural:
        return next(k for k in self.kurallar if k.id == kural_id)


class KatalogHatasi(ValueError):
    pass


def sql_literal(deger) -> str:
    """YAML'daki sabit değeri SQL ifadesine çevirir (sayı olduğu gibi, metin tırnaklı)."""
    if isinstance(deger, bool) or deger is None:
        raise KatalogHatasi(f"Desteklenmeyen sabit: {deger!r}")
    if isinstance(deger, (int, float)):
        return repr(deger)
    return "'" + str(deger).replace("'", "''") + "'"


def _secim(tablo: str, detay: str, kosul: str) -> str:
    anahtar = TABLO_ANAHTARI[tablo]
    return f"SELECT _satir, {anahtar} AS kayit_id, {detay} AS detay FROM {tablo} WHERE {kosul}"


def _zorunlu_sql(tablo: str, tanim: dict) -> str:
    kolonlar = tanim["kolonlar"]
    bos = [f"({k} IS NULL OR TRIM({k}) = '')" for k in kolonlar]
    detay = " || ".join(f"CASE WHEN {b} THEN '{k} ' ELSE '' END" for k, b in zip(kolonlar, bos))
    return _secim(tablo, f"'Boş: ' || {detay}", " OR ".join(bos))


def _izinli_degerler_sql(tablo: str, tanim: dict) -> str:
    kolon = tanim["kolon"]
    liste = ", ".join(sql_literal(d) for d in tanim["degerler"])
    kosul = f"{kolon} NOT IN ({liste})"
    if not tanim.get("bos_olabilir", False):
        kosul = f"({kosul} OR {kolon} IS NULL)"
    else:
        kosul = f"{kolon} IS NOT NULL AND {kosul}"
    return _secim(tablo, f"'Değer: ' || COALESCE({kolon}, 'boş')", kosul)


def _referans_sql(tablo: str, tanim: dict) -> str:
    kolon = tanim["kolon"]
    hedef_tablo, hedef_kolon = tanim["hedef"].split(".")
    kosul = f"{kolon} NOT IN (SELECT {hedef_kolon} FROM {hedef_tablo} WHERE {hedef_kolon} IS NOT NULL)"
    if tanim.get("bos_olabilir", False):
        kosul = f"{kolon} IS NOT NULL AND {kosul}"
    else:
        kosul = f"({kolon} IS NULL OR {kosul})"
    return _secim(tablo, f"'{hedef_tablo} içinde yok: ' || COALESCE({kolon}, 'boş')", kosul)


def _aralik_sql(tablo: str, tanim: dict) -> str:
    kolon = tanim["kolon"]
    ihlaller = [f"typeof({kolon}) NOT IN ('integer', 'real')"]
    if "min" in tanim:
        ihlaller.append(f"{kolon} < {sql_literal(tanim['min'])}")
    if "max" in tanim:
        ihlaller.append(f"{kolon} > {sql_literal(tanim['max'])}")
    kosul = f"{kolon} IS NOT NULL AND ({' OR '.join(ihlaller)})"
    return _secim(tablo, f"'{kolon} = ' || {kolon}", kosul)


def _tarih_bicimi_sql(tablo: str, tanim: dict) -> str:
    gecersiz = [
        f"({k} IS NOT NULL AND strftime('{TARIH_BICIMI}', {k}) IS NOT {k})" for k in tanim["kolonlar"]
    ]
    detay = " || ".join(
        f"CASE WHEN {g} THEN '{k}=' || {k} || ' ' ELSE '' END" for k, g in zip(tanim["kolonlar"], gecersiz)
    )
    return _secim(tablo, detay, " OR ".join(gecersiz))


def _normalize_sql(tablo: str, tanim: dict) -> str:
    kolon = tanim["kolon"]
    return _secim(tablo, f"{kolon}", f"{kolon} IS NOT NULL")


DERLEYICILER = {
    "normalize": _normalize_sql,
    "zorunlu": _zorunlu_sql,
    "izinli_degerler": _izinli_degerler_sql,
    "referans": _referans_sql,
    "aralik": _aralik_sql,
    "tarih_bicimi": _tarih_bicimi_sql,
    "sql": lambda tablo, tanim: tanim["sql"].strip().rstrip(";"),
}


def kural_olustur(tanim: dict) -> Kural:
    """Tek bir YAML kural tanımını doğrular ve `Kural`a çevirir."""
    eksik = [a for a in ("id", "aciklama", "tablo", "tip", "siddet", "ele_alis") if a not in tanim]
    if eksik:
        raise KatalogHatasi(f"{tanim.get('id', '?')}: eksik alan {eksik}")
    if tanim["tablo"] not in TABLO_ANAHTARI:
        raise KatalogHatasi(f"{tanim['id']}: bilinmeyen tablo {tanim['tablo']}")
    if tanim["tip"] not in TIPLER:
        raise KatalogHatasi(f"{tanim['id']}: bilinmeyen tip {tanim['tip']}")
    if tanim["siddet"] not in SIDDETLER:
        raise KatalogHatasi(f"{tanim['id']}: bilinmeyen şiddet {tanim['siddet']}")
    if (tanim["tip"] == "normalize") != (tanim["siddet"] == "otomatik_duzelt"):
        raise KatalogHatasi(f"{tanim['id']}: otomatik_duzelt yalnızca normalize tipiyle kullanılır")
    try:
        sql = DERLEYICILER[tanim["tip"]](tanim["tablo"], tanim)
    except KeyError as exc:
        raise KatalogHatasi(f"{tanim['id']}: eksik alan {exc}") from exc
    return Kural(
        id=tanim["id"],
        aciklama=tanim["aciklama"],
        tablo=tanim["tablo"],
        tip=tanim["tip"],
        siddet=tanim["siddet"],
        ele_alis=tanim["ele_alis"],
        sql=sql,
        kolon=tanim.get("kolon"),
        degerler=tuple(tanim.get("degerler", ())),
        kuyruk=tanim.get("kuyruk"),
        alarm_esigi=tanim.get("alarm_esigi"),
        alarm=bool(tanim.get("alarm", True)),
    )


def katalog_yukle(yol: Path | None = None) -> Katalog:
    """YAML kataloğunu okur; kimliği tekrar eden ya da hatalı kural varsa `KatalogHatasi` verir."""
    metin = Path(yol or VARSAYILAN_KATALOG).read_text(encoding="utf-8")
    ham = yaml.safe_load(metin)
    kurallar = tuple(kural_olustur(t) for t in ham["kurallar"])
    kimlikler = [k.id for k in kurallar]
    tekrar = {k for k in kimlikler if kimlikler.count(k) > 1}
    if tekrar:
        raise KatalogHatasi(f"Tekrar eden kural kimliği: {sorted(tekrar)}")
    return Katalog(
        versiyon=str(ham["versiyon"]),
        ozet=hashlib.sha256(metin.encode("utf-8")).hexdigest()[:12],
        kurallar=kurallar,
        alarm=dict(ham.get("alarm", {})),
        ariza_kodu_guven_esigi=float(ham.get("ariza_kodu_guven_esigi", 0.6)),
    )
