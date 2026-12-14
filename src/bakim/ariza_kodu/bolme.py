"""Sızıntısız değerlendirme bölmeleri.

Aynı çekirdek ifade (normalize edilmiş not) hem eğitimde hem testte olursa model ezberden
doğru cevap verir. Bu yüzden katlar çekirdek ifadeye göre gruplanır ve sınıf dağılımı
korunarak (StratifiedGroupKFold) oluşturulur.
"""

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold


def gruplu_katlar(df: pd.DataFrame, n_kat: int = 5, seed: int = 42) -> np.ndarray:
    """Her satır için test olarak kullanıldığı katın numarasını döner."""
    kat = np.full(len(df), -1, dtype=int)
    sgkf = StratifiedGroupKFold(n_splits=n_kat, shuffle=True, random_state=seed)
    for i, (_, test_idx) in enumerate(sgkf.split(df, df["ariza_kodu"], groups=df["cekirdek"])):
        kat[test_idx] = i
    return kat


def llm_ornegi(df: pd.DataFrame, grup_basina: int = 4, seed: int = 42) -> pd.Index:
    """LLM değerlendirme alt kümesi: her çekirdek ifadeden en fazla `grup_basina` satır.

    Böylece tüm ifade kalıpları ve tüm sınıflar (az görülen O02 dahil) test edilir,
    API maliyeti ifade sayısıyla sınırlı kalır.
    """
    secilen = (
        df.groupby("cekirdek", group_keys=False)
        .apply(lambda g: g.sample(n=min(grup_basina, len(g)), random_state=seed), include_groups=False)
        .index
    )
    return pd.Index(sorted(secilen))
