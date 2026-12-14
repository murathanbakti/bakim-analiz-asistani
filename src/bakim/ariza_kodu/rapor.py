"""Değerlendirme ve tahmin sonuçlarını dosyaya yazar: CSV'ler, JSON özet ve markdown tablolar."""

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from bakim.ariza_kodu.metrikler import karisiklik, sinif_bazinda
from bakim.ariza_kodu.pipeline import LLM_YONTEMLERI, YEDEK_YONTEM, Degerlendirme

CSV_KOLONLARI = ["is_emri_id", "tahmin_edilen_kod", "guven_skoru", "yontem"]
TAHMIN_TABLOSU_KOLONLARI = [
    "is_emri_id", "ekip", "temiz", "tahmin_edilen_kod", "guven_skoru",
    "yontem", "bilinen_ifade_kodu", "ekip_uyumlu", "insan_onayi",
]


def md_tablo(df: pd.DataFrame, index: bool = False) -> str:
    df = df.reset_index() if index else df
    satirlar = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        satirlar.append("| " + " | ".join("" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v) for v in r) + " |")
    return "\n".join(satirlar)


def degerlendirme_json(d: Degerlendirme) -> dict:
    """`outputs/ariza_kodu_degerlendirme.json` içeriği."""
    return {
        "ayarlar": asdict(d.ayarlar),
        "veri": {
            "etiketli_ariza": len(d.tum),
            "cekirdek_ifade": int(d.tum["cekirdek"].nunique()),
            "llm_alt_kume": len(d.alt),
            "karsilastirma_kumesi": len(d.karsilastirma),
            "llm_alt_kume_cekirdek": int(d.alt["cekirdek"].nunique()),
            "sinif_dagilimi": d.tum["ariza_kodu"].value_counts().sort_index().to_dict(),
            "kat_dagilimi": pd.crosstab(d.tum["kat"], d.tum["ariza_kodu"]).to_dict(orient="index"),
        },
        "sizintili_referans_accuracy": d.sizintili_dogruluk,
        "tum_veri": d.tum_ozet,
        "alt_kume": d.ozet,
        "secilen_yontem": d.secilen,
        "esik": d.esik,
        "esik_kaynagi": d.esik_kaynagi,
        "yedek_yontem": YEDEK_YONTEM,
        "yedek_esik": d.yedek_esik,
        "llm": d.llm,
    }


def _yanlislar(df: pd.DataFrame, yontem: str, anahtar: str = "cekirdek", en_fazla: int | None = 20) -> pd.DataFrame:
    yanlis = df[df[yontem] != df["ariza_kodu"]]
    tablo = yanlis.groupby([anahtar, "ariza_kodu", yontem], dropna=False).size().rename("adet").reset_index()
    if en_fazla is not None:
        tablo = tablo.sort_values("adet", ascending=False).head(en_fazla)
    return tablo.rename(columns={yontem: "tahmin", "ariza_kodu": "gercek"})


def _karisiklik_tablosu(df: pd.DataFrame, yontem: str, kodlar: list[str]) -> str:
    return md_tablo(karisiklik(list(df["ariza_kodu"]), list(df[yontem]), kodlar).rename_axis("gercek"), index=True)


def _baslik(d: Degerlendirme) -> list[str]:
    llm = d.llm
    llm_satiri = f"- LLM koşuldu: {'evet' if llm['kosuldu'] else 'hayır'}"
    if llm["kosuldu"]:
        llm_satiri += (
            f" (model `{llm['model']}`, {llm['oy_sayisi']} oy, çıktı modu `{llm['cikti_modu']}`,"
            f" {llm['yeni_cagri']} yeni çağrı, {llm['onbellekten']} önbellekten, {llm['hata']} hata {llm['hata_turleri']},"
            f" cevap oranı {llm['cevap_orani']}, cevapsız kalan satırların sınıfları {llm['cevapsiz_siniflar']})"
        )
    v = degerlendirme_json(d)["veri"]
    return [
        "# Arıza kodu tahmini: sayısal sonuçlar",
        "",
        "Bu dosya `uv run python scripts/predict_codes.py` ile üretilir.",
        "",
        f"- Etiketli arıza: {v['etiketli_ariza']}, farklı çekirdek ifade: {v['cekirdek_ifade']}",
        f"- LLM alt kümesi: {v['llm_alt_kume']} satır, {v['llm_alt_kume_cekirdek']} çekirdek ifade;"
        f" tüm yöntemlerin cevap verdiği karşılaştırma kümesi: {v['karsilastirma_kumesi']} satır",
        llm_satiri,
        f"- Sızıntılı referans (rastgele bölme, TF-IDF) accuracy: {d.sizintili_dogruluk}",
        f"- Seçilen yöntem: `{d.secilen}`, insan onayı eşiği: {d.esik} (kaynak: {d.esik_kaynagi});"
        f" yedek `{YEDEK_YONTEM}` eşiği: {d.yedek_esik}",
        "",
    ]


def _yontem_karsilastirmasi(d: Degerlendirme) -> list[str]:
    satirlar = []
    for yontem, m in d.ozet.items():
        t = d.tum_ozet.get(yontem)
        satirlar.append(
            {
                "yontem": yontem,
                "karsilastirma_accuracy": m["accuracy"],
                "karsilastirma_macro_f1": m["macro_f1"],
                "tum_veri_accuracy": t["accuracy"] if t else "",
                "tum_veri_macro_f1": t["macro_f1"] if t else "",
            }
        )
    return ["## Yöntem karşılaştırması (gruplu 5 kat çapraz doğrulama)", "", md_tablo(pd.DataFrame(satirlar)), ""]


def _secilen_yontem(d: Degerlendirme) -> list[str]:
    llm_secildi = d.secilen in LLM_YONTEMLERI
    df = d.karsilastirma if llm_secildi else d.tum
    kume = "karşılaştırma kümesi" if llm_secildi else "tüm etiketli veri"
    return [
        f"## Confusion matrix: `{d.secilen}` ({kume})",
        "",
        _karisiklik_tablosu(df, d.secilen, d.kodlar),
        "",
        "## Sınıf bazında",
        "",
        md_tablo(sinif_bazinda(list(df["ariza_kodu"]), list(df[d.secilen]))),
        "",
        "## En sık yanlış tahminler (çekirdek ifade bazında)",
        "",
        md_tablo(_yanlislar(df, d.secilen)),
        "",
        f"## Güven eşiği tablosu: `{d.secilen}` ({d.esik_kaynagi})",
        "",
        md_tablo(d.secilen_esik_tablosu),
        "",
    ]


def _yedek_yontem(d: Degerlendirme) -> list[str]:
    if d.secilen == YEDEK_YONTEM:
        return []
    return [
        f"## Confusion matrix: `{YEDEK_YONTEM}` (tüm etiketli veri, LLM'siz en iyi yöntem)",
        "",
        _karisiklik_tablosu(d.tum, YEDEK_YONTEM, d.kodlar),
        "",
        md_tablo(sinif_bazinda(list(d.tum["ariza_kodu"]), list(d.tum[YEDEK_YONTEM]))),
        "",
        f"### `{YEDEK_YONTEM}` en sık yanlışları",
        "",
        md_tablo(_yanlislar(d.tum, YEDEK_YONTEM)),
        "",
    ]


def _esik_tablolari(d: Degerlendirme) -> list[str]:
    parcalar = []
    for yontem, tablo in d.esik_tablolari.items():
        parcalar += [f"### Eşik tablosu, karşılaştırma kümesi: `{yontem}`", "", md_tablo(tablo), ""]
    parcalar += [
        f"### Eşik tablosu, tüm etiketli veri: `{YEDEK_YONTEM}` (yedek yöntem)",
        "",
        md_tablo(d.yedek_esik_tablosu),
        "",
    ]
    return parcalar


def _diger_llm_yanlislari(d: Degerlendirme) -> list[str]:
    parcalar = []
    for yontem in LLM_YONTEMLERI:
        if yontem not in d.alt or yontem == d.secilen:
            continue
        tablo = _yanlislar(d.karsilastirma, yontem, anahtar="temiz", en_fazla=None)
        if len(tablo):
            parcalar += [f"### `{yontem}` yanlışları (karşılaştırma kümesi)", "", md_tablo(tablo), ""]
    return parcalar


def sonuc_markdown(d: Degerlendirme, tahmin: pd.DataFrame) -> str:
    """`outputs/ariza_kodu_sonuclar.md`: rapordaki tabloların her koşuda yeniden üretilen hali."""
    parcalar = (
        _baslik(d)
        + _yontem_karsilastirmasi(d)
        + _secilen_yontem(d)
        + _yedek_yontem(d)
        + _esik_tablolari(d)
        + _diger_llm_yanlislari(d)
        + ["## Kodu boş 25 kayıt için tahminler", "", md_tablo(tahmin[TAHMIN_TABLOSU_KOLONLARI]), ""]
    )
    return "\n".join(parcalar)


FORMUL_BASLANGICLARI = ("=", "+", "-", "@", "\t", "\r")


def csv_guvenli(df: pd.DataFrame) -> pd.DataFrame:
    """Metin hücrelerini Excel'de formül olarak çalışmayacak hale getirir (başına ' ekler); sayılara dokunmaz."""
    df = df.copy()
    for kolon in df.select_dtypes(include=["object", "str"]):
        df[kolon] = df[kolon].map(lambda v: "'" + v if isinstance(v, str) and v.startswith(FORMUL_BASLANGICLARI) else v)
    return df


def yaz(d: Degerlendirme, tahmin: pd.DataFrame, cikti: Path) -> dict[str, Path]:
    cikti.mkdir(parents=True, exist_ok=True)
    yollar = {
        "tahmin": cikti / "ariza_kodu_tahminleri.csv",
        "detay": cikti / "ariza_kodu_tahmin_detay.csv",
        "eval": cikti / "ariza_kodu_eval_tahminleri.csv",
        "oof": cikti / "ariza_kodu_oof_tahminleri.csv",
        "ozet": cikti / "ariza_kodu_degerlendirme.json",
        "md": cikti / "ariza_kodu_sonuclar.md",
    }
    csv_guvenli(tahmin[CSV_KOLONLARI]).to_csv(yollar["tahmin"], index=False)
    csv_guvenli(tahmin.drop(columns=["cogunluk"])).to_csv(yollar["detay"], index=False)
    csv_guvenli(d.alt).to_csv(yollar["eval"], index=False)
    csv_guvenli(d.tum).to_csv(yollar["oof"], index=False)
    json_metni = json.dumps(degerlendirme_json(d), ensure_ascii=False, indent=2, default=str)
    yollar["ozet"].write_text(json_metni, encoding="utf-8")
    yollar["md"].write_text(sonuc_markdown(d, tahmin), encoding="utf-8")
    return yollar
