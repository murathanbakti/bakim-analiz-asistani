"""Doğruluk metrikleri, güven skoru ve eşik tablosu."""

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score


def ozet(y_gercek: list[str], y_tahmin: list[str | None]) -> dict:
    """Accuracy ve macro-F1. Tahmin edilemeyen (None) satırlar yanlış sayılır."""
    tahmin = ["YOK" if t is None else t for t in y_tahmin]
    etiketler = sorted(set(y_gercek))
    return {
        "n": len(y_gercek),
        "accuracy": round(float(accuracy_score(y_gercek, tahmin)), 4),
        "macro_f1": round(float(f1_score(y_gercek, tahmin, labels=etiketler, average="macro", zero_division=0)), 4),
    }


def karisiklik(y_gercek: list[str], y_tahmin: list[str | None], kodlar: list[str]) -> pd.DataFrame:
    """Satır: gerçek kod, sütun: tahmin. Tahminsiz satırlar `YOK` sütununda."""
    tahmin = ["YOK" if t is None else t for t in y_tahmin]
    sutunlar = kodlar + (["YOK"] if "YOK" in tahmin else [])
    m = confusion_matrix(y_gercek, tahmin, labels=sutunlar)
    df = pd.DataFrame(m, index=sutunlar, columns=sutunlar)
    return df.loc[[k for k in kodlar if k in set(y_gercek)]]


def sinif_bazinda(y_gercek: list[str], y_tahmin: list[str | None]) -> pd.DataFrame:
    df = pd.DataFrame({"gercek": y_gercek, "tahmin": ["YOK" if t is None else t for t in y_tahmin]})
    satirlar = []
    for kod in sorted(df["gercek"].unique()):
        g = df[df["gercek"] == kod]
        dogru = int((g["tahmin"] == kod).sum())
        tahmin_edilen = int((df["tahmin"] == kod).sum())
        yanlis = g.loc[g["tahmin"] != kod, "tahmin"].value_counts()
        satirlar.append(
            {
                "kod": kod,
                "n": len(g),
                "dogru": dogru,
                "recall": round(dogru / len(g), 3),
                "precision": round(dogru / tahmin_edilen, 3) if tahmin_edilen else 0.0,
                "en_sik_karistigi": f"{yanlis.index[0]} ({yanlis.iloc[0]})" if len(yanlis) else "",
            }
        )
    return pd.DataFrame(satirlar)


def guven_skoru(p_tfidf: float, oy_orani: float | None, ekip_uyumlu: bool) -> float:
    """Sözel güven kullanılmaz.

    - LLM yoksa: TF-IDF modelinin seçilen koda verdiği olasılık.
    - LLM varsa: LLM oy oranı ile TF-IDF'in aynı koda verdiği olasılığın ortalaması; iki model
      ayrışınca TF-IDF olasılığı düşük kalır, skor da düşer.
    - Kod, iş emrini kapatan ekibin hiç girmediği bir kodsa skor yarıya iner.
    """
    temel = p_tfidf if oy_orani is None else (oy_orani + p_tfidf) / 2
    return round(float(temel) * (1.0 if ekip_uyumlu else 0.5), 4)


def esik_tablosu(guven: list[float], dogru: list[bool], esikler: list[float] | None = None) -> pd.DataFrame:
    """Her eşik için: otomatik kabul edilen oran (kapsam), bunların doğruluğu ve kaçan hata sayısı."""
    guven_a = np.asarray(guven, dtype=float)
    dogru_a = np.asarray(dogru, dtype=bool)
    esikler = esikler or [0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
    satirlar = []
    for e in esikler:
        kabul = guven_a >= e
        n = int(kabul.sum())
        satirlar.append(
            {
                "esik": e,
                "kapsam": round(n / len(guven_a), 3) if len(guven_a) else 0.0,
                "otomatik_n": n,
                "otomatik_dogruluk": round(float(dogru_a[kabul].mean()), 3) if n else None,
                "otomatik_hata": int((~dogru_a[kabul]).sum()),
                "insan_onayi_n": int((~kabul).sum()),
            }
        )
    return pd.DataFrame(satirlar)


def esik_sec(tablo: pd.DataFrame, hedef_dogruluk: float = 0.98, taban: float = 0.6) -> float:
    """Otomatik kabul edilenlerde hedef doğruluğu sağlayan en düşük eşik, `taban`ın altına inmeden.

    LLM oybirliğiyle bir kod seçip TF-IDF aynı koda %20'den az olasılık verdiğinde skor 0,6'nın
    altında kalır. Bu bant iki sinyalin ayrıştığı yerdir; test setinde hata görülmese bile
    otomatik kabul edilmez, çünkü sınırlı test setinde sıfır hata sıfır risk demek değildir.
    """
    uygun = tablo[(tablo["otomatik_dogruluk"].notna()) & (tablo["otomatik_dogruluk"] >= hedef_dogruluk)]
    secilen = float(uygun["esik"].min()) if not uygun.empty else float(tablo["esik"].max())
    return max(secilen, taban)
