"""Metrik kaydı ve `metrik_hesapla`: tanımlı metrikleri kırılım, filtre ve dönemle hesaplayan SQL kurucu.

Araçların SQL'i `guard.calistir` üzerinden salt okunur çalışır. Guard parametre bağlamadığı için filtre değerleri
veritabanındaki kapalı listeyle doğrulanıp tırnaklanarak SQL'e yazılır; kaydedilen SQL tek başına yeniden çalışır.
"""

import re
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from bakim.contracts import QueryStep
from bakim.guard import SorguReddedildi, calistir

IE = "v_is_emirleri"
PK = "v_parca_kullanim"
PK_TIPLI = "(SELECT p.*, e.ekipman_tipi FROM v_parca_kullanim p JOIN v_ekipman e USING (ekipman_id))"

METRIKLER: dict[str, dict[str, Any]] = {
    "ariza_sayisi": {"ad": "arıza sayısı", "kaynak": "ie", "ariza": True,
                     "ifade": "COUNT(*)", "kolon": "ariza_sayisi",
                     "ek": ["SUM(durus_suresi_dk) AS toplam_durus_dk"]},
    "durus": {"ad": "toplam hat duruşu (dk)", "kaynak": "ie", "ariza": True,
              "ifade": "SUM(durus_suresi_dk)", "kolon": "toplam_durus_dk",
              "ek": ["ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat", "COUNT(*) AS ariza_sayisi"]},
    "mttr": {"ad": "MTTR: kapalı ve zaman tutarlı arızalarda AVG(cozum_dk) / 60, açılış → kapanış (saat)",
             "kaynak": "ie", "ariza": True, "ifade": "ROUND(AVG(cozum_dk) / 60.0, 3)", "kolon": "mttr_saat",
             "kosul": "durum = 'Kapalı' AND zaman_tutarsiz = 0",
             "ek": ["COUNT(*) AS ariza_sayisi", "ROUND(AVG(cozum_dk), 1) AS mttr_dk",
                    "ROUND(AVG(bekleme_dk) / 60.0, 2) AS ort_bekleme_saat", "ROUND(AVG(bekleme_dk), 1) AS ort_bekleme_dk",
                    "ROUND(AVG(onarim_dk) / 60.0, 2) AS ort_onarim_saat", "ROUND(AVG(onarim_dk), 1) AS ort_onarim_dk"]},
    "mtbf": {"ad": "MTBF: dönem süresi / arıza sayısı (saat)", "kaynak": "ie", "ariza": True,
             "ifade": "ROUND((julianday('{bit}') - julianday('{bas}')) * 24.0 / COUNT(*), 2)", "kolon": "mtbf_saat",
             "ek": ["COUNT(*) AS ariza_sayisi", "ROUND((julianday('{bit}') - julianday('{bas}')) / COUNT(*), 2) AS mtbf_gun"]},
    "ort_bekleme": {"ad": "ortalama müdahaleye başlama süresi: AVG(bekleme_dk), açılış → müdahale (saat)",
                    "kaynak": "ie", "ariza": True, "ifade": "ROUND(AVG(bekleme_dk) / 60.0, 2)", "kolon": "ort_bekleme_saat",
                    "ek": ["COUNT(bekleme_dk) AS kayit_sayisi", "ROUND(AVG(bekleme_dk), 1) AS ort_bekleme_dk"]},
    "ort_durus": {"ad": "arıza başına ortalama duruş (dk)", "kaynak": "ie", "ariza": True,
                  "ifade": "ROUND(AVG(durus_suresi_dk), 1)", "kolon": "ort_durus_dk",
                  "ek": ["COUNT(*) AS ariza_sayisi", "SUM(durus_suresi_dk) AS toplam_durus_dk"]},
    "durussuz_oran": {"ad": "duruşa yol açmayan (duruş 0) arıza oranı (%)", "kaynak": "ie", "ariza": True,
                      "ifade": "ROUND(100.0 * SUM(CASE WHEN durus_suresi_dk = 0 THEN 1 ELSE 0 END) / COUNT(*), 2)",
                      "kolon": "durussuz_oran_yuzde",
                      "ek": ["COUNT(*) AS ariza_sayisi", "SUM(CASE WHEN durus_suresi_dk = 0 THEN 1 ELSE 0 END) AS durussuz_ariza"]},
    "tekrar": {"ad": "aynı ekipmanda aynı arıza kodunun tekrar sayısı", "kaynak": "ie", "ariza": True,
               "ifade": "COUNT(*)", "kolon": "tekrar_sayisi", "ek": [], "boyut": "ekipman_kod",
               "kosul": "ariza_kodu IS NOT NULL"},
    "is_emri_sayisi": {"ad": "iş emri sayısı (bütün tipler)", "kaynak": "ie", "ariza": False,
                       "ifade": "COUNT(*)", "kolon": "is_emri_sayisi",
                       "ek": ["ROUND(SUM(iscilik_saat), 1) AS iscilik_saat"]},
    "iscilik": {"ad": "toplam işçilik (saat)", "kaynak": "ie", "ariza": False,
                "ifade": "ROUND(SUM(iscilik_saat), 1)", "kolon": "iscilik_saat", "ek": ["COUNT(*) AS is_emri_sayisi"]},
    "planli_pay": {"ad": "planlı bakım payı: iş emri sayısı bazında Planlı Bakım / tümü (%)", "kaynak": "ie", "ariza": False,
                   "ifade": "ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2)",
                   "kolon": "planli_pay_yuzde",
                   "ek": ["SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim",
                          "SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) AS kestirimci",
                          "COUNT(*) AS toplam_is_emri"]},
    "parca_maliyeti": {"ad": "yedek parça maliyeti, adet × güncel birim fiyat (TL; tarihsel fiyat yok)", "kaynak": "pk",
                       "ariza": False, "ifade": "ROUND(SUM(tutar_tl), 2)", "kolon": "parca_maliyeti_tl",
                       "ek": ["SUM(adet) AS parca_adedi"]},
    "parca_adedi": {"ad": "kullanılan parça adedi", "kaynak": "pk", "ariza": False,
                    "ifade": "SUM(adet)", "kolon": "parca_adedi", "ek": ["ROUND(SUM(tutar_tl), 2) AS parca_maliyeti_tl"]},
}

BOYUTLAR: dict[str, dict[str, Any]] = {
    "ekipman": {"ie": ["ekipman_id", "ekipman_adi", "hat"], "pk": ["ekipman_id", "ekipman_adi", "hat"]},
    "hat": {"ie": ["tesis", "hat"], "pk": ["tesis", "hat"]}, "tesis": {"ie": ["tesis"], "pk": ["tesis"]},
    "ekipman_tipi": {"ie": ["ekipman_tipi"], "pk": ["ekipman_tipi"]},
    "kritiklik": {"ie": ["kritiklik"], "pk": ["kritiklik"], "sirali": True},
    "kategori": {"ie": ["ariza_kategorisi"], "bos_degil": "ariza_kategorisi"},
    "ariza_kodu": {"ie": ["ariza_kodu", "ariza_kodu_aciklama"], "pk": ["ariza_kodu"], "bos_degil": "ariza_kodu"},
    "ekip": {"ie": ["ekip"]}, "durum": {"ie": ["durum"]}, "is_emri_tipi": {"ie": ["is_emri_tipi"], "pk": ["is_emri_tipi"]},
    "oncelik": {"ie": ["oncelik"], "sirali": True}, "malzeme": {"pk": ["malzeme_kodu", "malzeme_adi"]},
    "yil": {"ie": ["yil"], "pk": ["yil"], "sirali": True}, "ceyrek": {"ie": ["ceyrek"], "pk": ["ceyrek"], "sirali": True},
    "ay": {"ie": ["ay"], "pk": ["ay"], "sirali": True}, "ekipman_kod": {"ie": ["ekipman_id", "ekipman_adi", "ariza_kodu"]},
}
KIRILIMLAR = [b for b in BOYUTLAR if b != "ekipman_kod"]

FILTRELER: dict[str, tuple[str, set[str]]] = {
    "tesis": ("tesis", {"ie", "pk"}), "hat": ("hat", {"ie", "pk"}), "ekipman": ("ekipman_adi", {"ie", "pk"}),
    "ekipman_tipi": ("ekipman_tipi", {"ie", "pk"}), "kritiklik": ("kritiklik", {"ie", "pk"}),
    "ariza_kodu": ("ariza_kodu", {"ie", "pk"}), "kategori": ("ariza_kategorisi", {"ie"}), "ekip": ("ekip", {"ie"}),
    "durum": ("durum", {"ie"}), "is_emri_tipi": ("is_emri_tipi", {"ie", "pk"}), "oncelik": ("oncelik", {"ie"}),
    "malzeme": ("malzeme_adi", {"pk"}),
}

TAHMINLI = {"ariza_kodu": "ariza_kodu_tamamlanmis", "ariza_kategorisi": "ariza_kategorisi_tamamlanmis"}

DEGER_SQL = """\
SELECT 'tesis' AS tur, tesis AS deger, NULL AS ek FROM v_ekipman GROUP BY tesis
UNION ALL SELECT 'hat', hat, tesis FROM v_ekipman GROUP BY hat, tesis
UNION ALL SELECT 'ekipman', ekipman_adi, ekipman_id FROM v_ekipman
UNION ALL SELECT 'ekipman_tipi', ekipman_tipi, NULL FROM v_ekipman GROUP BY ekipman_tipi
UNION ALL SELECT 'kritiklik', kritiklik, NULL FROM v_ekipman GROUP BY kritiklik
UNION ALL SELECT 'ariza_kodu', ariza_kodu, aciklama FROM ariza_kodlari
UNION ALL SELECT 'kategori', ariza_kategorisi, NULL FROM ariza_kodlari GROUP BY ariza_kategorisi
UNION ALL SELECT 'ekip', ekip, NULL FROM v_is_emirleri GROUP BY ekip
UNION ALL SELECT 'durum', durum, NULL FROM v_is_emirleri GROUP BY durum
UNION ALL SELECT 'is_emri_tipi', is_emri_tipi, NULL FROM v_is_emirleri GROUP BY is_emri_tipi
UNION ALL SELECT 'oncelik', oncelik, NULL FROM v_is_emirleri GROUP BY oncelik
UNION ALL SELECT 'malzeme', malzeme_adi, malzeme_kodu FROM malzemeler
ORDER BY tur, deger"""

TAKMA_ADLI = {"ekipman", "malzeme"}
DONEM_ORNEKLERI = "tum_veri, 2025, 2026-H1, 2026-Q1, 2026-05, son_6_ay, onceki_6_ay, son_12_ay, son_3_ay, 2025-03-01/2025-05-31"


class ParametreHatasi(ValueError):
    """Araç parametresi geçersiz; mesaj modele döner ve izinli değerleri söyler."""


@dataclass
class Donem:
    bas: str
    bit: str
    etiket: str

    @property
    def gun(self) -> int:
        return (date.fromisoformat(self.bit) - date.fromisoformat(self.bas)).days

    def metin(self) -> str:
        son = date.fromisoformat(self.bit) - timedelta(days=1)
        return f"{self.etiket} ({self.bas} – {son.isoformat()}, {self.gun} gün)"


@dataclass
class Meta:
    veri_bas: str
    veri_bit: str
    ref: str

    @property
    def bitis_sonrasi(self) -> str:
        return (date.fromisoformat(self.veri_bit) + timedelta(days=1)).isoformat()

    def tum(self) -> Donem:
        return Donem(self.veri_bas, self.bitis_sonrasi, "tüm veri")


def ay_kaydir(tarih: str, fark: int) -> str:
    """`tarih`in ayının ilk gününden `fark` ay kaydırılmış ayın ilk günü."""
    t = int(tarih[:4]) * 12 + int(tarih[5:7]) - 1 + fark
    return date(t // 12, t % 12 + 1, 1).isoformat()


def tirnak(deger: Any) -> str:
    if isinstance(deger, int) and not isinstance(deger, bool):
        return str(deger)
    return "'" + str(deger).replace("'", "''") + "'"


def sade(metin: Any) -> str:
    """Türkçe harfleri katlayıp küçültür: 'Sıcak Haddehane' → 'sicak haddehane'."""
    s = str(metin or "").replace("İ", "i").replace("I", "i").lower()
    return s.translate(str.maketrans("çğıöşüâî", "cgiosuai"))


def sorgu(conn: sqlite3.Connection, sql: str, amac: str, max_satir: int = 500) -> QueryStep:
    """SQL'i guard üzerinden çalıştırır; sonucu yuvarlamadan `QueryStep` olarak döner."""
    try:
        sonuc = calistir(conn, sql, max_satir=max_satir)
    except SorguReddedildi as hata:
        return QueryStep(amac=amac, sql=sql, hata=str(hata))
    return QueryStep(amac=amac, sql=sonuc.sql, kolonlar=sonuc.kolonlar, satirlar=sonuc.satirlar,
                     satir_sayisi=sonuc.toplam_satir, sure_ms=sonuc.sure_ms)


def _ic_sorgu(conn: sqlite3.Connection, sql: str) -> list[list[Any]]:
    adim = sorgu(conn, sql, "", 5_000)
    if adim.hata:
        raise RuntimeError(adim.hata)
    return adim.satirlar


def meta_oku(conn: sqlite3.Connection) -> Meta:
    m = dict(_ic_sorgu(conn, "SELECT anahtar, deger FROM meta"))
    return Meta(m["veri_baslangic"], m["veri_bitis"], m["referans_tarihi"])


def degerler(conn: sqlite3.Connection, satirlar: list[list[Any]] | None = None) -> dict[str, list[tuple[str, Any]]]:
    """Filtre adı → [(değer, ek bilgi)] kapalı listesi, veritabanından."""
    sozluk: dict[str, list[tuple[str, Any]]] = {}
    for tur, deger, ek in satirlar if satirlar is not None else _ic_sorgu(conn, DEGER_SQL):
        if deger is not None:
            sozluk.setdefault(tur, []).append((str(deger), ek))
    return sozluk


def secim(ad: str, deger: Any, izinli: list[str], varsayilan: str | None = None) -> str:
    if deger in (None, "") and varsayilan is not None:
        return varsayilan
    if deger not in izinli:
        raise ParametreHatasi(f"'{ad}' için geçersiz değer {deger!r}. İzinli değerler: {', '.join(izinli)}.")
    return str(deger)


def tamsayi(ad: str, deger: Any, alt: int, ust: int, varsayilan: int | None) -> int | None:
    if deger in (None, "", 0):
        return varsayilan
    if not (str(deger).isdigit() and alt <= int(deger) <= ust):
        raise ParametreHatasi(f"'{ad}' {alt}–{ust} arası bir tamsayı olmalı, gelen: {deger!r}.")
    return int(deger)


def filtreleri_dogrula(conn: sqlite3.Connection, ham: Any, izinli_adlar: list[str]) -> dict[str, list[str]]:
    """Filtre adlarını ve değerlerini kapalı listeye göre doğrular; ekipman/malzeme kodunu ada çevirir."""
    if ham in (None, "", {}):
        return {}
    if not isinstance(ham, dict):
        raise ParametreHatasi("'filtreler' bir nesne olmalı, ör. {\"tesis\": [\"Sıcak Haddehane\"]}.")
    sozluk = degerler(conn)
    sonuc: dict[str, list[str]] = {}
    for ad, liste in ham.items():
        if ad not in izinli_adlar:
            raise ParametreHatasi(f"Geçersiz filtre adı {ad!r}. İzinli filtreler: {', '.join(izinli_adlar)}.")
        kabul = {sade(d): d for d, _ in sozluk.get(ad, [])}
        kabul |= {sade(ek): d for d, ek in sozluk.get(ad, []) if ad in TAKMA_ADLI and ek}
        for v in liste if isinstance(liste, list) else [liste]:
            if sade(v) not in kabul:
                secenek = [d for d, _ in sozluk.get(ad, [])]
                ipucu = f"İzinli değerler: {', '.join(secenek)}."
                if len(secenek) > 20:
                    from bakim.semantik.varliklar import adaylar
                    yakin = ", ".join(a[1] for a in adaylar(sozluk, str(v), ad)) or "yok"
                    ipucu = f"En yakın değerler: {yakin}. Aramak için varlik_bul aracını kullan."
                raise ParametreHatasi(f"'{ad}' filtresinde veride olmayan değer {v!r}. {ipucu}")
            if kabul[sade(v)] not in sonuc.setdefault(ad, []):
                sonuc[ad].append(kabul[sade(v)])
    return sonuc


def filtre_kosullari(filtreler: dict[str, list[str]]) -> list[str]:
    return [
        f"{FILTRELER[ad][0]} IN ({', '.join(tirnak(int(v) if ad == 'oncelik' else v) for v in liste)})"
        for ad, liste in filtreler.items()
    ]


def filtre_metni(filtreler: dict[str, list[str]]) -> str:
    return "; ".join(f"{k} = {', '.join(v)}" for k, v in filtreler.items()) or "yok"


def donem_coz(ham: Any, meta: Meta) -> Donem:
    """Hazır dönem adını ya da 'YYYY-MM-DD/YYYY-MM-DD' (bitiş dahil) aralığını çözer; veri aralığına kırpar."""
    s = str(ham or "").strip()
    if s in ("", "tum_veri", "tum", "tumu"):
        return meta.tum()
    son = meta.bitis_sonrasi
    hazir = {
        "son_3_ay": (ay_kaydir(meta.ref, -2), son),
        "son_6_ay": (ay_kaydir(meta.ref, -5), son),
        "onceki_6_ay": (ay_kaydir(meta.ref, -11), ay_kaydir(meta.ref, -5)),
        "son_12_ay": (ay_kaydir(meta.ref, -11), son),
    }
    if s in hazir:
        bas, bit = hazir[s]
    elif re.fullmatch(r"\d{4}", s):
        bas, bit = f"{s}-01-01", f"{int(s) + 1}-01-01"
    elif m := re.fullmatch(r"(\d{4})-H([12])", s):
        bas = f"{m[1]}-{'01' if m[2] == '1' else '07'}-01"
        bit = ay_kaydir(bas, 6)
    elif m := re.fullmatch(r"(\d{4})-Q([1-4])", s):
        bas = f"{m[1]}-{3 * int(m[2]) - 2:02d}-01"
        bit = ay_kaydir(bas, 3)
    elif re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", s):
        bas, bit = f"{s}-01", ay_kaydir(f"{s}-01", 1)
    elif m := re.fullmatch(r"(\d{4}-\d{2}-\d{2})/(\d{4}-\d{2}-\d{2})", s):
        try:
            bas = date.fromisoformat(m[1]).isoformat()
            bit = (date.fromisoformat(m[2]) + timedelta(days=1)).isoformat()
        except ValueError:
            raise ParametreHatasi(f"Geçersiz tarih: {s!r}.") from None
    else:
        raise ParametreHatasi(f"Geçersiz dönem {s!r}. Örnekler: {DONEM_ORNEKLERI}.")
    bas, bit = max(bas, meta.veri_bas), min(bit, son)
    if bas >= bit:
        raise ParametreHatasi(f"Dönem {s!r} veri aralığının ({meta.veri_bas} – {meta.veri_bit}) dışında.")
    return Donem(bas, bit, s)


def _tahminli(metin: str) -> str:
    for k, v in TAHMINLI.items():
        metin = re.sub(rf"\b{k}\b", v, metin)
    return metin


def metrik_hesapla(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    """Tanımlı bir metriği kırılım, filtre ve dönemle hesaplar (tek SQL)."""
    metrik = secim("metrik", argumanlar.get("metrik"), list(METRIKLER))
    tan = METRIKLER[metrik]
    kaynak = tan["kaynak"]
    kirilim = argumanlar.get("kirilim") or []
    kirilim = [secim("kirilim", k, KIRILIMLAR) for k in ([kirilim] if isinstance(kirilim, str) else kirilim)]
    if len(kirilim) > 2:
        raise ParametreHatasi("'kirilim' en fazla 2 öğe alabilir.")
    kirilim = [tan["boyut"]] if tan.get("boyut") else kirilim
    izinli_filtre = [a for a, (_, destek) in FILTRELER.items() if kaynak in destek]
    filtreler = filtreleri_dogrula(conn, argumanlar.get("filtreler"), izinli_filtre)
    meta = meta_oku(conn)
    aralik = None if str(argumanlar.get("donem") or "") in ("", "tum_veri") else donem_coz(argumanlar["donem"], meta)
    donem = aralik or meta.tum()
    ilk_n = tamsayi("ilk_n", argumanlar.get("ilk_n"), 1, 100, None)
    azalan = secim("siralama", argumanlar.get("siralama"), ["azalan", "artan"], "azalan") == "azalan"
    tahminli = bool(argumanlar.get("tahminli_kod"))
    if tahminli and kaynak != "ie":
        raise ParametreHatasi("'tahminli_kod' yalnızca iş emri metriklerinde kullanılabilir.")

    bkol: list[str] = []
    kosul: list[str] = []
    for b in kirilim:
        kolonlar = BOYUTLAR[b].get(kaynak)
        if not kolonlar:
            raise ParametreHatasi(f"'{b}' kırılımı '{metrik}' metriğinde kullanılamaz.")
        bkol += [c for c in kolonlar if c not in bkol and not (tahminli and c == "ariza_kodu_aciklama")]
        if BOYUTLAR[b].get("bos_degil"):
            kosul.append(f"{BOYUTLAR[b]['bos_degil']} IS NOT NULL")
    secilen = [f"{TAHMINLI[c]} AS {c}" if tahminli and c in TAHMINLI else c for c in bkol]
    secilen.append(f"{tan['ifade'].format(bas=donem.bas, bit=donem.bit)} AS {tan['kolon']}")
    secilen += [e.format(bas=donem.bas, bit=donem.bit) for e in tan["ek"]]
    if tan["ariza"] and "is_emri_tipi" not in filtreler:
        kosul.append("is_emri_tipi = 'Arıza'")
    if tan.get("kosul"):
        kosul.append(tan["kosul"])
    kosul += filtre_kosullari(filtreler)
    if aralik:
        kosul.append(f"acilis_zamani >= '{aralik.bas}' AND acilis_zamani < '{aralik.bit}'")
    if tahminli:
        kosul = [_tahminli(k) for k in kosul]
    tablo = IE if kaynak == "ie" else (PK_TIPLI if "ekipman_tipi" in filtreler or "ekipman_tipi" in kirilim else PK)

    sql = f"SELECT {', '.join(secilen)}\nFROM {tablo}"
    if kosul:
        sql += "\nWHERE " + "\n  AND ".join(kosul)
    if bkol:
        sql += f"\nGROUP BY {', '.join(_tahminli(c) if tahminli else c for c in bkol)}"
        sira = f"{tan['kolon']} {'DESC' if azalan else 'ASC'}, {', '.join(bkol)}"
        if not ilk_n and any(BOYUTLAR[b].get("sirali") for b in kirilim):
            sira = ", ".join(bkol)
        sql += f"\nORDER BY {sira}\nLIMIT {ilk_n or 500}"

    aciklama = (f"metrik_hesapla: {tan['ad']} | kırılım: {', '.join(kirilim) or 'yok'} | dönem: {donem.metin()} | "
                f"filtre: {filtre_metni(filtreler)}" + (" | boş arıza kodları tahminle doldurulmuş" if tahminli else ""))
    return [sorgu(conn, sql, aciklama)]
