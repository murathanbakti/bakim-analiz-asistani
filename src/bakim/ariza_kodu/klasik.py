"""LLM'siz yöntemler: çoğunluk sınıfı ve TF-IDF karakter n-gram + lojistik regresyon."""

from collections import Counter

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def cogunluk_kodu(kodlar: pd.Series) -> str:
    """Çoğunluk sınıfı yöntemi: eğitimde en sık görülen kod."""
    return Counter(kodlar).most_common(1)[0][0]


def tfidf_modeli(alpha: float = 0.1) -> Pipeline:
    """Karakter n-gram (2–5, kelime sınırlı) TF-IDF + dengeli sınıf ağırlıklı lojistik regresyon."""
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
            ("lr", LogisticRegression(alpha=alpha, class_weight="balanced", max_iter=5000)),
        ]
    )


def ekip_kod_haritasi(df: pd.DataFrame) -> dict[str, set[str]]:
    """Etiketli veride her ekibin hangi kodları girdiği."""
    return {ekip: set(g["ariza_kodu"]) for ekip, g in df.groupby("ekip")}


def ekip_uyumlu(kod: str | None, ekip: str | None, harita: dict[str, set[str]]) -> bool:
    """Kod, iş emrini kapatan ekibin geçmişte girdiği kodlardan biri mi. Bilinmeyen ekip uyumlu sayılır."""
    if kod is None:
        return False
    if ekip not in harita:
        return True
    return kod in harita[ekip]


def ekip_kisitli(olasilik: np.ndarray, siniflar: list[str], ekipler: list[str], harita: dict[str, set[str]]) -> np.ndarray:
    """Ekibin hiç girmediği kodların olasılığını sıfırlar ve yeniden normalize eder."""
    maske = np.array([[ekip not in harita or k in harita[ekip] for k in siniflar] for ekip in ekipler], dtype=float)
    kisitli = olasilik * maske
    toplam = kisitli.sum(axis=1, keepdims=True)
    return np.where(toplam > 0, kisitli / np.where(toplam > 0, toplam, 1), olasilik)


class OrnekHavuzu:
    """Few-shot için etiketli çekirdek ifadeler arasında TF-IDF benzerliğiyle arama."""

    def __init__(self, df: pd.DataFrame, vektorlestirici: TfidfVectorizer):
        temsil = (
            df.groupby("cekirdek")
            .agg(
                ariza_kodu=("ariza_kodu", lambda s: s.mode().iloc[0]),
                temiz=("temiz", lambda s: s.mode().iloc[0]),
                n=("ariza_kodu", "size"),
            )
            .reset_index()
        )
        self.temsil = temsil
        self.vek = vektorlestirici
        self.matris = vektorlestirici.transform(temsil["cekirdek"])

    def benzerler(self, cekirdek: str, k: int = 8) -> list[dict]:
        skor = (self.matris @ self.vek.transform([cekirdek]).T).toarray().ravel()
        sira = np.argsort(-skor)[:k]
        return [
            {"not": self.temsil.at[i, "temiz"], "ariza_kodu": self.temsil.at[i, "ariza_kodu"], "benzerlik": float(skor[i])}
            for i in sira
        ]

    def bilinen_kod(self, cekirdek: str) -> str | None:
        """Çekirdek ifade etiketli veride birebir varsa en sık kodu."""
        eslesen = self.temsil[self.temsil["cekirdek"] == cekirdek]
        return None if eslesen.empty else eslesen["ariza_kodu"].iloc[0]
