"""Doğruluk metrikleri."""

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
