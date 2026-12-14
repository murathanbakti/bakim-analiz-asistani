"""Arıza iş emirlerini ve kod listesini temiz veri katmanından okur."""

from pathlib import Path

import pandas as pd

from bakim.ariza_kodu.normalize import normalize_not, temiz_not
from bakim.db import connect_readonly

KOD_SQL = "SELECT ariza_kodu, ariza_kategorisi, aciklama FROM ariza_kodlari ORDER BY ariza_kodu"
NOT_SQL = """
SELECT is_emri_id, ekipman_tipi, ekip, ariza_kodu, aciklama
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
ORDER BY is_emri_id
"""


def not_cercevesi(df: pd.DataFrame) -> pd.DataFrame:
    """Not metninden `cekirdek` (normalize) ve `temiz` (LLM'e giden) kolonlarını ekler."""
    df = df.copy()
    df["aciklama"] = df["aciklama"].fillna("")
    df["cekirdek"] = df["aciklama"].map(normalize_not)
    df["temiz"] = df["aciklama"].map(temiz_not)
    return df


def yukle(db_path: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(kodlar, etiketli arızalar, kodu boş arızalar) döner."""
    with connect_readonly(db_path) as conn:
        kodlar = pd.read_sql_query(KOD_SQL, conn)
        notlar = pd.read_sql_query(NOT_SQL, conn)
    notlar = not_cercevesi(notlar)
    etiketli = notlar[notlar["ariza_kodu"].notna()].reset_index(drop=True)
    etiketsiz = notlar[notlar["ariza_kodu"].isna()].reset_index(drop=True)
    return kodlar, etiketli, etiketsiz
