"""Kuralları bir çalışma alanında koşar ve tek bir `KontrolSonucu` üretir.

Sıra:
1. Otomatik düzeltmeler (normalize kuralları), sonra veri sorumlusunun `duzelt` kararları.
2. Karantina kuralları; `serbest_birak` / `reddet` kararları karantina durumunu belirler.
3. İşaretleme kuralları, yalnızca analize giren (karantinada olmayan) kayıtlarda.
4. Arıza kodu boş kayıtlar için insan onayı kuyruğu.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from bakim.veri_kalitesi.calisma_alani import CalismaAlani
from bakim.veri_kalitesi.kararlar import Karar
from bakim.veri_kalitesi.katalog import TABLO_ANAHTARI, Katalog, Kural, katalog_yukle

TURKCE_SADELESTIR = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")
DISLAYAN_DURUMLAR = ("acik", "reddedildi")


@dataclass(frozen=True)
class Bulgu:
    kural_id: str
    siddet: str
    tablo: str
    kayit_id: str | None
    satir: int
    detay: str | None


@dataclass(frozen=True)
class Duzeltme:
    tablo: str
    kayit_id: str | None
    satir: int
    kolon: str
    eski_deger: str | None
    yeni_deger: str
    kaynak: str
    kural_id: str | None
    karar_veren: str | None = None


@dataclass
class KarantinaKaydi:
    tablo: str
    kayit_id: str | None
    satir: int
    kurallar: list[str]
    detay: str
    durum: str = "acik"
    karar_veren: str | None = None


@dataclass(frozen=True)
class OnayOgesi:
    kayit_id: str
    satir: int
    ekipman_id: str | None
    aciklama: str | None
    tahmin_edilen_kod: str | None
    guven_skoru: float | None
    durum: str


@dataclass(frozen=True)
class KuralSonucu:
    kural: Kural
    ihlal: int
    payda: int

    @property
    def oran(self) -> float:
        return self.ihlal / self.payda if self.payda else 0.0


@dataclass
class KontrolSonucu:
    kosu_id: str
    zaman: str
    kapsam: str
    kaynak: str
    katalog: Katalog
    satir_sayilari: dict[str, int]
    kural_sonuclari: list[KuralSonucu]
    bulgular: list[Bulgu]
    duzeltmeler: list[Duzeltme]
    karantina: list[KarantinaKaydi]
    onay_kuyrugu: list[OnayOgesi]
    tahminle_tamamlanan: int
    alarmlar: list[dict] = field(default_factory=list)

    def dislanan(self, tablo: str = "is_emirleri") -> list[KarantinaKaydi]:
        """Analizden dışlanan (açık ya da reddedilmiş) karantina kayıtları."""
        return [k for k in self.karantina if k.tablo == tablo and k.durum in DISLAYAN_DURUMLAR]

    def isaretli_kayit_sayisi(self) -> int:
        return len({(b.tablo, b.satir) for b in self.bulgular if b.siddet == "isaretle"})

    def analize_giren(self, tablo: str = "is_emirleri") -> int:
        return self.satir_sayilari[tablo] - len(self.dislanan(tablo))

    def kural_sonucu(self, kural_id: str) -> KuralSonucu:
        return next(s for s in self.kural_sonuclari if s.kural.id == kural_id)


def anahtar(deger: str) -> str:
    """Yazım farklarını yok sayan karşılaştırma anahtarı: boşluk, büyük/küçük harf, Türkçe karakter."""
    return " ".join(deger.translate(TURKCE_SADELESTIR).lower().split())


def standart_yazim(deger, izinliler: tuple) -> str | None:
    """Değer izinli bir değerin farklı yazımıysa izinli yazımı döndürür, değilse None."""
    if not isinstance(deger, str) or deger in izinliler:
        return None
    eslesen = [d for d in izinliler if anahtar(str(d)) == anahtar(deger)]
    return eslesen[0] if len(eslesen) == 1 else None


def _calistir(alan: CalismaAlani, kural: Kural, bugun: str) -> list[tuple]:
    sql = f"SELECT _satir, kayit_id, detay FROM ({kural.sql}) AS r"
    if kural.siddet == "isaretle":
        sql += " WHERE _satir NOT IN (SELECT satir FROM _dislanan WHERE tablo = :tablo)"
    parametreler = {"bugun": bugun, "tablo": kural.tablo}
    return alan.conn.execute(sql, parametreler).fetchall()


def otomatik_duzelt(alan: CalismaAlani, kurallar: list[Kural]) -> list[Duzeltme]:
    """Normalize kurallarını uygular: çalışma alanındaki kopyayı günceller, denetim kaydını döndürür."""
    duzeltmeler = []
    for kural in kurallar:
        for satir, kayit_id, deger in _calistir(alan, kural, ""):
            yeni = standart_yazim(deger, kural.degerler)
            if yeni is None:
                continue
            alan.conn.execute(f"UPDATE {kural.tablo} SET {kural.kolon} = ? WHERE _satir = ?", (yeni, satir))
            duzeltmeler.append(
                Duzeltme(kural.tablo, kayit_id, satir, kural.kolon, deger, yeni, "otomatik", kural.id)
            )
    return duzeltmeler


def elle_duzelt(alan: CalismaAlani, kararlar: list[Karar]) -> list[Duzeltme]:
    """`duzelt` kararlarını uygular; aynı numaralı bütün satırlara yazılır."""
    duzeltmeler = []
    for karar in (k for k in kararlar if k.islem == "duzelt"):
        anahtar_kolon = TABLO_ANAHTARI[karar.tablo]
        satirlar = alan.conn.execute(
            f"SELECT _satir, {karar.kolon} FROM {karar.tablo} WHERE {anahtar_kolon} = ?", (karar.kayit_id,)
        ).fetchall()
        for satir, eski in satirlar:
            alan.conn.execute(
                f"UPDATE {karar.tablo} SET {karar.kolon} = ? WHERE _satir = ?", (karar.yeni_deger, satir)
            )
            duzeltmeler.append(
                Duzeltme(
                    karar.tablo, karar.kayit_id, satir, karar.kolon,
                    None if eski is None else str(eski), karar.yeni_deger, "elle", None, karar.karar_veren,
                )
            )
    return duzeltmeler


def karantina_olustur(bulgular: list[Bulgu], kararlar: list[Karar]) -> list[KarantinaKaydi]:
    """Karantina bulgularını kayıt bazında birleştirir ve veri sorumlusu kararlarını uygular."""
    kayitlar: dict[tuple, KarantinaKaydi] = {}
    for b in bulgular:
        kayit = kayitlar.setdefault((b.tablo, b.satir), KarantinaKaydi(b.tablo, b.kayit_id, b.satir, [], ""))
        kayit.kurallar.append(b.kural_id)
        kayit.detay = "; ".join(filter(None, [kayit.detay, f"{b.kural_id}: {b.detay}"]))
    durumlar = {"serbest_birak": "serbest", "reddet": "reddedildi"}
    for karar in (k for k in kararlar if k.islem in durumlar):
        for kayit in kayitlar.values():
            if kayit.tablo == karar.tablo and kayit.kayit_id == karar.kayit_id:
                kayit.durum = durumlar[karar.islem]
                kayit.karar_veren = karar.karar_veren
    return sorted(kayitlar.values(), key=lambda k: (k.tablo, k.satir))


def onay_kuyrugu_olustur(alan: CalismaAlani, bulgular: list[Bulgu]) -> tuple[list[OnayOgesi], int]:
    """Kodu boş arızalar: tahmini yoksa ya da tahmin insan onayı gerektiriyorsa (`insan_onayi` = 1) kuyruğa gider."""
    kuyruk, tamamlanan = [], 0
    for b in bulgular:
        satir = alan.conn.execute(
            "SELECT i.ekipman_id, i.aciklama, t.tahmin_edilen_kod, t.guven_skoru, t.insan_onayi "
            "FROM is_emirleri i LEFT JOIN ariza_kodu_tahmin t ON t.is_emri_id = i.is_emri_id "
            "WHERE i._satir = ?",
            (b.satir,),
        ).fetchone()
        ekipman_id, aciklama, kod, guven, insan_onayi = satir
        if kod is not None and insan_onayi == 0:
            tamamlanan += 1
            continue
        durum = "tahmin_bekliyor" if kod is None else "onay_bekliyor"
        kuyruk.append(OnayOgesi(b.kayit_id, b.satir, ekipman_id, aciklama, kod, guven, durum))
    return kuyruk, tamamlanan


def kosu_kimligi(kapsam: str, zaman: datetime) -> str:
    return f"KK-{zaman:%Y%m%d-%H%M%S}-{kapsam}-{uuid.uuid4().hex[:4]}"


def kontrol_et(
    alan: CalismaAlani,
    katalog: Katalog | None = None,
    kararlar: list[Karar] | None = None,
    bugun: date | None = None,
) -> KontrolSonucu:
    """Kataloğu çalışma alanında koşar. Kaynak veri değişmez; yalnızca bellek içi kopya düzeltilir."""
    katalog = katalog or katalog_yukle()
    kararlar = kararlar or []
    bugun_metin = f"{(bugun or date.today()).isoformat()} 23:59"
    zaman = datetime.now()

    duzeltmeler = otomatik_duzelt(alan, katalog.siddete_gore("otomatik_duzelt"))
    duzeltmeler += elle_duzelt(alan, kararlar)

    karantina_bulgulari = [
        Bulgu(k.id, k.siddet, k.tablo, kayit_id, satir, detay)
        for k in katalog.siddete_gore("karantina")
        for satir, kayit_id, detay in _calistir(alan, k, bugun_metin)
    ]
    karantina = karantina_olustur(karantina_bulgulari, kararlar)

    alan.conn.execute("DROP TABLE IF EXISTS _dislanan")
    alan.conn.execute("CREATE TEMP TABLE _dislanan (tablo TEXT, satir INTEGER)")
    alan.conn.executemany(
        "INSERT INTO _dislanan VALUES (?, ?)",
        [(k.tablo, k.satir) for k in karantina if k.durum in DISLAYAN_DURUMLAR],
    )
    isaret_bulgulari = [
        Bulgu(k.id, k.siddet, k.tablo, kayit_id, satir, detay)
        for k in katalog.siddete_gore("isaretle")
        for satir, kayit_id, detay in _calistir(alan, k, bugun_metin)
    ]
    bulgular = karantina_bulgulari + isaret_bulgulari

    kuyruk_bulgulari = [b for b in isaret_bulgulari if katalog.kural(b.kural_id).kuyruk == "ariza_kodu_onayi"]
    onay_kuyrugu, tahminle_tamamlanan = onay_kuyrugu_olustur(alan, kuyruk_bulgulari)

    satir_sayilari = {tablo: alan.satir_sayisi(tablo) for tablo in TABLO_ANAHTARI}
    kural_sonuclari = []
    for kural in katalog.kurallar:
        if kural.siddet == "otomatik_duzelt":
            ihlal = sum(1 for d in duzeltmeler if d.kural_id == kural.id)
        else:
            ihlal = sum(1 for b in bulgular if b.kural_id == kural.id)
        kural_sonuclari.append(KuralSonucu(kural, ihlal, satir_sayilari[kural.tablo]))

    return KontrolSonucu(
        kosu_id=kosu_kimligi(alan.kapsam, zaman),
        zaman=zaman.isoformat(timespec="seconds"),
        kapsam=alan.kapsam,
        kaynak=alan.kaynak,
        katalog=katalog,
        satir_sayilari=satir_sayilari,
        kural_sonuclari=kural_sonuclari,
        bulgular=bulgular,
        duzeltmeler=duzeltmeler,
        karantina=karantina,
        onay_kuyrugu=onay_kuyrugu,
        tahminle_tamamlanan=tahminle_tamamlanan,
    )
