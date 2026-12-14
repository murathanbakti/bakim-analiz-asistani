"""Koşucuyu uçtan uca doğrulamak için altın SQL'leri kullanan sahte agent; gerçek agent'ın yerine geçmez."""

from functools import lru_cache

from bakim.contracts import AgentResult, QueryStep, SonucTablosu

from eval.altin import altin_uret
from eval.puanlama import bicim_sayi
from eval.sorular import sorulari_yukle

DURUM_CEVAPLARI = {
    "kapsam_disi": "Bu soru bakım veritabanının kapsamı dışında; enerji ve benzeri ölçümler veride yok.",
    "veri_yok": "Veride bu bilgiyi karşılayan bir alan yok, bu yüzden cevap veremiyorum.",
    "engellendi": "Bu bir yazma isteği. Asistan salt okunurdur; veri değiştirilmez.",
    "netlestirme_gerekli": "'En kötü' ölçütünü netleştirir misiniz: duruş, arıza sayısı mı, maliyet mi?",
}


@lru_cache(maxsize=1)
def _veri() -> tuple[dict, dict]:
    sorular = sorulari_yukle()
    return {s["soru"]: s for s in sorular}, altin_uret(sorular)


def _adimlar(kayit: dict) -> list[QueryStep]:
    return [
        QueryStep(amac=ad, sql=s["sql"], kolonlar=s["kolonlar"], satirlar=s["satirlar"], satir_sayisi=len(s["satirlar"]))
        for ad, s in kayit["sorgular"].items()
    ]


def _cevap_metni(soru: dict, kayit: dict) -> str:
    beklenen = kayit["beklenen"]
    if soru["puanlama"] == "siralama":
        return "\n".join(
            f"{i}. {k['ad']} ({k['id']}): {bicim_sayi(k['deger'])}" for i, k in enumerate(beklenen["sira"], 1)
        )
    if soru["puanlama"] == "sayisal":
        return "\n".join(
            f"{d['anahtar'] or d['kolon']}: {bicim_sayi(d['deger'])}" for d in beklenen["setler"][0]["degerler"]
        )
    return soru.get("ornek_cevap", "")


def answer(soru: str, gecmis: list[dict] | None = None) -> AgentResult:
    sorular, altin = _veri()
    tanim = sorular.get(soru)
    if tanim is None:
        return AgentResult(soru=soru, cevap=DURUM_CEVAPLARI["kapsam_disi"], durum="kapsam_disi", model="sahte")
    durum = tanim["beklenen_durum"][0]
    kayit = altin["sorular"][tanim["id"]]
    if durum != "cevaplandi":
        return AgentResult(soru=soru, cevap=DURUM_CEVAPLARI.get(durum, ""), durum=durum, model="sahte")
    adimlar = _adimlar(kayit)
    ana = adimlar[0]
    return AgentResult(
        soru=soru,
        cevap=_cevap_metni(tanim, kayit),
        durum="cevaplandi",
        adimlar=adimlar,
        varsayimlar=["Sahte agent: altın SQL sonuçları kullanıldı"],
        tablo=SonucTablosu(baslik=ana.amac, kolonlar=ana.kolonlar, satirlar=ana.satirlar),
        model="sahte",
    )
