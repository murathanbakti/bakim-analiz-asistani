"""Değerlendirme ve nihai tahmin akışı.

Değerlendirme beş adımdan oluşur:
1. `capraz_dogrulama`: gruplu katlarda LLM'siz yöntemler, tüm etiketli veri üzerinde.
2. `llm_alt_kumesi`: her çekirdek ifadeden birkaç satır; LLM yöntemleri yalnızca burada koşar.
3. `karsilastirma_kumesi`: bütün yöntemlerin cevap verdiği satırlar.
4. `yontem_sec`: karşılaştırma kümesinde en yüksek macro-F1.
5. `esik_belirle`: seçilen yöntem için insan onayı eşiği.

Ardından `tahmin_et`, seçilen yöntem ve eşikle kodu boş arızaları tahmin eder.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from bakim.ariza_kodu.bolme import gruplu_katlar, llm_ornegi
from bakim.ariza_kodu.klasik import (
    OrnekHavuzu,
    cogunluk_kodu,
    ekip_kisitli,
    ekip_kod_haritasi,
    ekip_uyumlu,
    tfidf_modeli,
)
from bakim.ariza_kodu.llm_siniflandirici import LLMSiniflandirici, oyla, talimat_suphesi
from bakim.ariza_kodu.metrikler import esik_sec, esik_tablosu, guven_skoru, ozet

KLASIK_YONTEMLER = ["cogunluk", "tfidf_lr", "tfidf_lr_ekip"]
LLM_YONTEMLERI = ["llm_zero_shot", "llm_few_shot"]
YEDEK_YONTEM = "tfidf_lr_ekip"
ESIKLER = [0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]


@dataclass
class Ayarlar:
    n_kat: int = 5
    seed: int = 42
    grup_basina: int = 4
    oy_sayisi: int = 3
    few_shot_k: int = 8
    hedef_dogruluk: float = 0.98
    esikler: list[float] = field(default_factory=lambda: list(ESIKLER))


@dataclass
class TfidfCiktisi:
    """TF-IDF modelinin her satır ve her kod için olasılıkları (ekip kısıtsız ve kısıtlı)."""

    kodlar: list[str]
    olasilik: np.ndarray
    olasilik_ekip: np.ndarray

    def kod(self, ekipli: bool) -> list[str]:
        p = self.olasilik_ekip if ekipli else self.olasilik
        return [self.kodlar[i] for i in p.argmax(axis=1)]

    def p(self, satir: int, kod: str | None, ekipli: bool = True) -> float:
        if kod not in self.kodlar:
            return 0.0
        p = self.olasilik_ekip if ekipli else self.olasilik
        return float(p[satir, self.kodlar.index(kod)])


@dataclass
class CaprazDogrulama:
    """1. adımın çıktısı. `tum`: her etiketli satır, kendi katının dışında eğitilmiş modellerin tahminleriyle."""

    tum: pd.DataFrame
    tfidf: TfidfCiktisi
    havuzlar: dict[int, OrnekHavuzu]
    haritalar: dict[int, dict[str, set[str]]]


@dataclass
class Degerlendirme:
    ayarlar: Ayarlar
    kodlar: list[str]
    tum: pd.DataFrame
    alt: pd.DataFrame
    karsilastirma: pd.DataFrame
    tum_ozet: dict
    ozet: dict
    secilen: str
    esik: float
    esik_kaynagi: str
    secilen_esik_tablosu: pd.DataFrame
    esik_tablolari: dict[str, pd.DataFrame]
    yedek_esik: float
    yedek_esik_tablosu: pd.DataFrame
    sizintili_dogruluk: float
    llm: dict


def _tfidf_tahmin(egitim: pd.DataFrame, hedef: pd.DataFrame, kodlar: list[str]) -> tuple[TfidfCiktisi, OrnekHavuzu]:
    """`egitim` üzerinde TF-IDF modeli kurar, `hedef` için olasılıkları ve few-shot örnek havuzunu döner."""
    model = tfidf_modeli().fit(egitim["cekirdek"], egitim["ariza_kodu"])
    ham = model.predict_proba(hedef["cekirdek"])
    olasilik = np.zeros((len(hedef), len(kodlar)))
    for j, kod in enumerate(model.classes_):
        olasilik[:, kodlar.index(kod)] = ham[:, j]
    olasilik_ekip = ekip_kisitli(olasilik, kodlar, list(hedef["ekip"]), ekip_kod_haritasi(egitim))
    havuz = OrnekHavuzu(egitim, model.named_steps["tfidf"])
    return TfidfCiktisi(kodlar, olasilik, olasilik_ekip), havuz


def _klasik_kolonlar(
    df: pd.DataFrame, tf: TfidfCiktisi, cogunluk: list[str], haritalar: list[dict[str, set[str]]]
) -> pd.DataFrame:
    df = df.copy()
    df["cogunluk"] = cogunluk
    df["tfidf_lr"] = tf.kod(ekipli=False)
    df["tfidf_lr_ekip"] = tf.kod(ekipli=True)
    df["guven_tfidf_lr"] = [
        guven_skoru(tf.p(i, kod, ekipli=False), None, ekip_uyumlu(kod, ekip, harita))
        for i, (kod, ekip, harita) in enumerate(zip(df["tfidf_lr"], df["ekip"], haritalar))
    ]
    df["guven_tfidf_lr_ekip"] = [guven_skoru(tf.p(i, kod), None, True) for i, kod in enumerate(df["tfidf_lr_ekip"])]
    return df


def _llm_kolonlar(
    df: pd.DataFrame,
    tf: TfidfCiktisi,
    tf_satirlari: list[int],
    havuzlar: list[OrnekHavuzu],
    haritalar: list[dict[str, set[str]]],
    sinif: LLMSiniflandirici,
    ayarlar: Ayarlar,
) -> pd.DataFrame:
    """Her satır için zero-shot ve few-shot oyları, oy sonucu ve güven skoru."""
    df = df.copy()
    notlar = list(df["temiz"])
    ornekler = [havuz.benzerler(c, ayarlar.few_shot_k) for havuz, c in zip(havuzlar, df["cekirdek"])]
    oylar = {"llm_zero_shot": sinif.toplu(notlar), "llm_few_shot": sinif.toplu(notlar, ornekler)}
    for yontem, cevaplar in oylar.items():
        kararlar = [oyla(c) for c in cevaplar]
        df[f"{yontem}_oylar"] = [",".join(x or "-" for x in c) for c in cevaplar]
        df[yontem] = [kod for kod, _ in kararlar]
        df[f"{yontem}_cevap_var"] = [any(c) for c in cevaplar]
        df[f"guven_{yontem}"] = [
            guven_skoru(tf.p(i, kod), oran, ekip_uyumlu(kod, ekip, harita))
            for (kod, oran), i, ekip, harita in zip(kararlar, tf_satirlari, df["ekip"], haritalar)
        ]
    return df


def yontem_ozeti(df: pd.DataFrame, yontemler: list[str]) -> dict:
    return {y: ozet(list(df["ariza_kodu"]), list(df[y])) for y in yontemler}


def yontem_esik_tablosu(df: pd.DataFrame, yontem: str, esikler: list[float]) -> pd.DataFrame:
    return esik_tablosu(list(df[f"guven_{yontem}"]), list(df[yontem] == df["ariza_kodu"]), esikler)


def sizintili_referans(etiketli: pd.DataFrame, seed: int) -> float:
    """Rastgele (gruplamasız) bölmede TF-IDF doğruluğu: sızıntının sonucu ne kadar şişirdiğini göstermek için."""
    tahmin = np.empty(len(etiketli), dtype=object)
    for egitim, test in StratifiedKFold(5, shuffle=True, random_state=seed).split(etiketli, etiketli["ariza_kodu"]):
        model = tfidf_modeli().fit(etiketli["cekirdek"].iloc[egitim], etiketli["ariza_kodu"].iloc[egitim])
        tahmin[test] = model.predict(etiketli["cekirdek"].iloc[test])
    return round(float((tahmin == etiketli["ariza_kodu"].to_numpy()).mean()), 4)


def capraz_dogrulama(etiketli: pd.DataFrame, kodlar: list[str], ayarlar: Ayarlar) -> CaprazDogrulama:
    """1. adım: her kat için kalan katlarda model kurup o katı tahmin eder.

    Katlar çekirdek ifadeye göre gruplu olduğu için hiçbir satır kendi ifadesini eğitimde görmez.
    """
    tum = etiketli.reset_index(drop=True)
    tum["kat"] = gruplu_katlar(tum, ayarlar.n_kat, ayarlar.seed)
    olasilik = np.zeros((len(tum), len(kodlar)))
    olasilik_ekip = np.zeros_like(olasilik)
    cogunluk = np.empty(len(tum), dtype=object)
    havuzlar: dict[int, OrnekHavuzu] = {}
    haritalar: dict[int, dict[str, set[str]]] = {}
    for kat in range(ayarlar.n_kat):
        test = (tum["kat"] == kat).to_numpy()
        egitim = tum[~test]
        tf, havuzlar[kat] = _tfidf_tahmin(egitim, tum[test], kodlar)
        olasilik[test] = tf.olasilik
        olasilik_ekip[test] = tf.olasilik_ekip
        cogunluk[test] = cogunluk_kodu(egitim["ariza_kodu"])
        haritalar[kat] = ekip_kod_haritasi(egitim)
    tf = TfidfCiktisi(kodlar, olasilik, olasilik_ekip)
    tum = _klasik_kolonlar(tum, tf, list(cogunluk), [haritalar[k] for k in tum["kat"]])
    return CaprazDogrulama(tum, tf, havuzlar, haritalar)


def llm_alt_kumesi(cd: CaprazDogrulama, sinif: LLMSiniflandirici | None, ayarlar: Ayarlar) -> pd.DataFrame:
    """2. adım: her çekirdek ifadeden `grup_basina` satır; few-shot örnekleri satırın eğitim katlarından gelir."""
    alt = cd.tum.loc[llm_ornegi(cd.tum, ayarlar.grup_basina, ayarlar.seed)]
    if sinif is None:
        return alt
    havuzlar = [cd.havuzlar[k] for k in alt["kat"]]
    haritalar = [cd.haritalar[k] for k in alt["kat"]]
    return _llm_kolonlar(alt, cd.tfidf, list(alt.index), havuzlar, haritalar, sinif, ayarlar)


def karsilastirma_kumesi(alt: pd.DataFrame, llm_var: bool) -> pd.DataFrame:
    """3. adım: LLM'in API hatası yüzünden cevapsız kaldığı satırlar, karşılaştırma adil olsun diye çıkarılır."""
    if not llm_var:
        return alt
    cevapli = np.logical_and.reduce([alt[f"{y}_cevap_var"].to_numpy() for y in LLM_YONTEMLERI])
    return alt[cevapli]


def yontem_sec(ozetler: dict) -> str:
    """4. adım: çoğunluk sınıfı dışında en yüksek macro-F1; eşitlikte accuracy, sonra listede önce gelen (daha basit) yöntem."""
    adaylar = [y for y in ozetler if y != "cogunluk"]
    return max(adaylar, key=lambda y: (ozetler[y]["macro_f1"], ozetler[y]["accuracy"], -adaylar.index(y)))


def esik_belirle(df: pd.DataFrame, yontem: str, ayarlar: Ayarlar) -> tuple[float, pd.DataFrame]:
    """5. adım: eşik tablosunu çıkarır ve hedef doğruluğu sağlayan eşiği seçer."""
    tablo = yontem_esik_tablosu(df, yontem, ayarlar.esikler)
    return esik_sec(tablo, ayarlar.hedef_dogruluk), tablo


def _llm_bilgisi(sinif: LLMSiniflandirici | None, alt: pd.DataFrame, karsilastirma: pd.DataFrame) -> dict:
    if sinif is None:
        return {"kosuldu": False}
    cevapsiz = ~alt.index.isin(karsilastirma.index)
    return {
        "kosuldu": True,
        **sinif.durum(),
        "gecersiz_oy": {y: int(sum(o.split(",").count("-") for o in alt[f"{y}_oylar"])) for y in LLM_YONTEMLERI},
        "alt_kume_tamami": yontem_ozeti(alt, LLM_YONTEMLERI),
        "cevap_orani": {y: round(float(alt[f"{y}_cevap_var"].mean()), 4) for y in LLM_YONTEMLERI},
        "cevapsiz_siniflar": alt.loc[cevapsiz, "ariza_kodu"].value_counts().to_dict(),
    }


def degerlendir(
    kod_tablosu: pd.DataFrame,
    etiketli: pd.DataFrame,
    ayarlar: Ayarlar,
    sinif: LLMSiniflandirici | None = None,
) -> Degerlendirme:
    """Beş adımı sırayla çalıştırır; bütün yöntemler aynı satırlar üzerinde karşılaştırılır."""
    kodlar = list(kod_tablosu["ariza_kodu"])
    cd = capraz_dogrulama(etiketli, kodlar, ayarlar)
    alt = llm_alt_kumesi(cd, sinif, ayarlar)
    karsilastirma = karsilastirma_kumesi(alt, sinif is not None)
    llm = _llm_bilgisi(sinif, alt, karsilastirma)

    yontemler = KLASIK_YONTEMLER + (LLM_YONTEMLERI if sinif is not None else [])
    ozetler = yontem_ozeti(karsilastirma, yontemler)
    secilen = yontem_sec(ozetler)

    llm_secildi = secilen in LLM_YONTEMLERI
    esik, secilen_tablo = esik_belirle(karsilastirma if llm_secildi else cd.tum, secilen, ayarlar)
    yedek_esik, yedek_tablo = esik_belirle(cd.tum, YEDEK_YONTEM, ayarlar)

    return Degerlendirme(
        ayarlar=ayarlar,
        kodlar=kodlar,
        tum=cd.tum,
        alt=alt,
        karsilastirma=karsilastirma,
        tum_ozet=yontem_ozeti(cd.tum, KLASIK_YONTEMLER),
        ozet=ozetler,
        secilen=secilen,
        esik=esik,
        esik_kaynagi="karsilastirma_kumesi" if llm_secildi else "tum_veri",
        secilen_esik_tablosu=secilen_tablo,
        esik_tablolari={y: yontem_esik_tablosu(karsilastirma, y, ayarlar.esikler) for y in yontemler if y != "cogunluk"},
        yedek_esik=yedek_esik,
        yedek_esik_tablosu=yedek_tablo,
        sizintili_dogruluk=sizintili_referans(cd.tum, ayarlar.seed),
        llm=llm,
    )


def _llm_yedegi(df: pd.DataFrame, secilen: str, yedek_esik: float) -> pd.DataFrame:
    """LLM hiç cevap vermediyse ya da oylar berabere kaldıysa TF-IDF + ekip kısıtına düşer ve bunu etiketler."""
    df = df.copy()
    cevapsiz = ~df[f"{secilen}_cevap_var"]
    beraberlik = df["tahmin_edilen_kod"].isna() & ~cevapsiz
    df.loc[cevapsiz, "tahmin_edilen_kod"] = df.loc[cevapsiz, YEDEK_YONTEM]
    df.loc[cevapsiz, "guven_skoru"] = df.loc[cevapsiz, f"guven_{YEDEK_YONTEM}"]
    df.loc[cevapsiz, "yontem"] = f"{YEDEK_YONTEM}|{secilen}_cevap_vermedi"
    df.loc[cevapsiz, "esik"] = yedek_esik
    df.loc[beraberlik, "tahmin_edilen_kod"] = df.loc[beraberlik, YEDEK_YONTEM]
    df.loc[beraberlik, "guven_skoru"] = df.loc[beraberlik, f"guven_{YEDEK_YONTEM}"] * 0.5
    df.loc[beraberlik, "yontem"] = f"{YEDEK_YONTEM}|{secilen}_oy_beraberligi"
    return df


def tahmin_et(
    kod_tablosu: pd.DataFrame,
    etiketli: pd.DataFrame,
    etiketsiz: pd.DataFrame,
    secilen: str,
    esik: float,
    yedek_esik: float,
    ayarlar: Ayarlar,
    sinif: LLMSiniflandirici | None = None,
) -> pd.DataFrame:
    """Kodu boş arızalar için tüm etiketli veriyle kurulan modellerle tahmin ve tutarlılık kontrolleri."""
    kodlar = list(kod_tablosu["ariza_kodu"])
    harita = ekip_kod_haritasi(etiketli)
    df = etiketsiz.reset_index(drop=True)
    n = len(df)
    tf, havuz = _tfidf_tahmin(etiketli, df, kodlar)
    df = _klasik_kolonlar(df, tf, [cogunluk_kodu(etiketli["ariza_kodu"])] * n, [harita] * n)
    df["bilinen_ifade_kodu"] = [havuz.bilinen_kod(c) for c in df["cekirdek"]]
    if sinif is not None:
        df = _llm_kolonlar(df, tf, list(range(n)), [havuz] * n, [harita] * n, sinif, ayarlar)

    df["tahmin_edilen_kod"] = df[secilen]
    df["guven_skoru"] = df[f"guven_{secilen}"]
    df["yontem"] = secilen if sinif is not None else f"{secilen}|llm_kosulmadi"
    df["esik"] = esik
    if secilen in LLM_YONTEMLERI:
        df = _llm_yedegi(df, secilen, yedek_esik)

    df["ekip_uyumlu"] = [ekip_uyumlu(k, e, harita) for k, e in zip(df["tahmin_edilen_kod"], df["ekip"])]
    df["bilinen_ifade_uyumlu"] = [b is None or b == k for b, k in zip(df["bilinen_ifade_kodu"], df["tahmin_edilen_kod"])]
    df["talimat_suphesi"] = [talimat_suphesi(n) for n in df["aciklama"]]
    df["insan_onayi"] = (
        (df["guven_skoru"] < df["esik"]) | ~df["ekip_uyumlu"] | ~df["bilinen_ifade_uyumlu"] | df["talimat_suphesi"]
    )
    return df
