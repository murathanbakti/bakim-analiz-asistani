"""Değerlendirme ve nihai tahmin akışı.

Değerlendirme dört adımdan oluşur:
1. `capraz_dogrulama`: gruplu katlarda LLM'siz yöntemler, tüm etiketli veri üzerinde.
2. `llm_alt_kumesi`: her çekirdek ifadeden birkaç satır; LLM yöntemleri yalnızca burada koşar.
3. `karsilastirma_kumesi`: bütün yöntemlerin cevap verdiği satırlar.
4. `yontem_sec`: karşılaştırma kümesinde en yüksek macro-F1.

Ardından `tahmin_et`, seçilen yöntemle kodu boş arızaları tahmin eder; model kodu kendisi seçer ve gerekçesini yazar.
Formül ya da eşik yok. Yalnızca mantıksal kontrollerden biri tutarsa kayıt insan onayına gider: kod işi kapatan ekibin
hiç girmediği bir kod, bilinen bir ifadeyle çelişki, notta talimat şüphesi ya da LLM'in cevap vermemesi.
"""

from dataclasses import dataclass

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
from bakim.ariza_kodu.llm_siniflandirici import LLMSiniflandirici, oyla, secilen_gerekce, talimat_suphesi
from bakim.ariza_kodu.metrikler import ozet

KLASIK_YONTEMLER = ["cogunluk", "tfidf_lr", "tfidf_lr_ekip"]
LLM_YONTEMLERI = ["llm_zero_shot", "llm_few_shot"]
YEDEK_YONTEM = "tfidf_lr_ekip"


@dataclass
class Ayarlar:
    n_kat: int = 5
    seed: int = 42
    grup_basina: int = 4
    oy_sayisi: int = 3
    few_shot_k: int = 8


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


def _klasik_kolonlar(df: pd.DataFrame, tf: TfidfCiktisi, cogunluk: list[str]) -> pd.DataFrame:
    df = df.copy()
    df["cogunluk"] = cogunluk
    df["tfidf_lr"] = tf.kod(ekipli=False)
    df["tfidf_lr_ekip"] = tf.kod(ekipli=True)
    df["guven_tfidf_lr"] = [round(tf.p(i, kod, ekipli=False), 4) for i, kod in enumerate(df["tfidf_lr"])]
    df["guven_tfidf_lr_ekip"] = [round(tf.p(i, kod), 4) for i, kod in enumerate(df["tfidf_lr_ekip"])]
    return df


def _llm_kolonlar(df: pd.DataFrame, havuzlar: list[OrnekHavuzu], sinif: LLMSiniflandirici, ayarlar: Ayarlar) -> pd.DataFrame:
    """Her satır için zero-shot ve few-shot oyları, oy sonucu ve oy oranı (seçilen koda giden oyların payı)."""
    df = df.copy()
    notlar = list(df["temiz"])
    ornekler = [havuz.benzerler(c, ayarlar.few_shot_k) for havuz, c in zip(havuzlar, df["cekirdek"])]
    oylar = {"llm_zero_shot": sinif.toplu_oylar(notlar), "llm_few_shot": sinif.toplu_oylar(notlar, ornekler)}
    for yontem, cevaplar in oylar.items():
        kodlar = [[kod for kod, _ in c] for c in cevaplar]
        kararlar = [oyla(k) for k in kodlar]
        df[f"{yontem}_oylar"] = [",".join(x or "-" for x in k) for k in kodlar]
        df[yontem] = [kod for kod, _ in kararlar]
        df[f"{yontem}_cevap_var"] = [any(k) for k in kodlar]
        df[f"guven_{yontem}"] = [round(oran, 4) for _, oran in kararlar]
        df[f"{yontem}_gerekce"] = [secilen_gerekce(c, kod) for c, (kod, _) in zip(cevaplar, kararlar)]
    return df


def yontem_ozeti(df: pd.DataFrame, yontemler: list[str]) -> dict:
    return {y: ozet(list(df["ariza_kodu"]), list(df[y])) for y in yontemler}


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
    tum = _klasik_kolonlar(tum, tf, list(cogunluk))
    return CaprazDogrulama(tum, tf, havuzlar, haritalar)


def llm_alt_kumesi(cd: CaprazDogrulama, sinif: LLMSiniflandirici | None, ayarlar: Ayarlar) -> pd.DataFrame:
    """2. adım: her çekirdek ifadeden `grup_basina` satır; few-shot örnekleri satırın eğitim katlarından gelir."""
    alt = cd.tum.loc[llm_ornegi(cd.tum, ayarlar.grup_basina, ayarlar.seed)]
    if sinif is None:
        return alt
    return _llm_kolonlar(alt, [cd.havuzlar[k] for k in alt["kat"]], sinif, ayarlar)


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

    return Degerlendirme(
        ayarlar=ayarlar,
        kodlar=kodlar,
        tum=cd.tum,
        alt=alt,
        karsilastirma=karsilastirma,
        tum_ozet=yontem_ozeti(cd.tum, KLASIK_YONTEMLER),
        ozet=ozetler,
        secilen=secilen,
        sizintili_dogruluk=sizintili_referans(cd.tum, ayarlar.seed),
        llm=llm,
    )


def _llm_yedegi(df: pd.DataFrame, secilen: str) -> pd.DataFrame:
    """LLM hiç cevap vermediyse ya da oylar berabere kaldıysa TF-IDF + ekip kısıtına düşer ve bunu etiketler."""
    df = df.copy()
    cevapsiz = ~df[f"{secilen}_cevap_var"]
    beraberlik = df["tahmin_edilen_kod"].isna() & ~cevapsiz
    df.loc[cevapsiz, "tahmin_edilen_kod"] = df.loc[cevapsiz, YEDEK_YONTEM]
    df.loc[cevapsiz, "guven_skoru"] = df.loc[cevapsiz, f"guven_{YEDEK_YONTEM}"]
    df.loc[cevapsiz, "yontem"] = f"{YEDEK_YONTEM}|{secilen}_cevap_vermedi"
    df.loc[beraberlik, "tahmin_edilen_kod"] = df.loc[beraberlik, YEDEK_YONTEM]
    df.loc[beraberlik, "guven_skoru"] = df.loc[beraberlik, f"guven_{YEDEK_YONTEM}"]
    df.loc[beraberlik, "yontem"] = f"{YEDEK_YONTEM}|{secilen}_oy_beraberligi"
    return df


def tahmin_et(
    kod_tablosu: pd.DataFrame,
    etiketli: pd.DataFrame,
    etiketsiz: pd.DataFrame,
    secilen: str,
    ayarlar: Ayarlar,
    sinif: LLMSiniflandirici | None = None,
) -> pd.DataFrame:
    """Kodu boş arızalar için tüm etiketli veriyle kurulan modellerle tahmin ve tutarlılık kontrolleri."""
    kodlar = list(kod_tablosu["ariza_kodu"])
    harita = ekip_kod_haritasi(etiketli)
    df = etiketsiz.reset_index(drop=True)
    n = len(df)
    tf, havuz = _tfidf_tahmin(etiketli, df, kodlar)
    df = _klasik_kolonlar(df, tf, [cogunluk_kodu(etiketli["ariza_kodu"])] * n)
    df["bilinen_ifade_kodu"] = [havuz.bilinen_kod(c) for c in df["cekirdek"]]
    if sinif is not None:
        df = _llm_kolonlar(df, [havuz] * n, sinif, ayarlar)

    df["tahmin_edilen_kod"] = df[secilen]
    df["guven_skoru"] = df[f"guven_{secilen}"]
    df["yontem"] = secilen if sinif is not None else f"{secilen}|llm_kosulmadi"
    if secilen in LLM_YONTEMLERI:
        df = _llm_yedegi(df, secilen)

    df["model_cevap_verdi"] = (secilen in LLM_YONTEMLERI) & (df["yontem"] == secilen)
    df["model_gerekcesi"] = df[f"{secilen}_gerekce"].where(df["model_cevap_verdi"], "") if secilen in LLM_YONTEMLERI else ""

    df["ekip_uyumlu"] = [ekip_uyumlu(k, e, harita) for k, e in zip(df["tahmin_edilen_kod"], df["ekip"])]
    df["bilinen_ifade_uyumlu"] = [b is None or b == k for b, k in zip(df["bilinen_ifade_kodu"], df["tahmin_edilen_kod"])]
    df["talimat_suphesi"] = [talimat_suphesi(n) for n in df["aciklama"]]
    df["insan_onayi"] = (
        ~df["model_cevap_verdi"] | ~df["ekip_uyumlu"] | ~df["bilinen_ifade_uyumlu"] | df["talimat_suphesi"]
    )
    return df
