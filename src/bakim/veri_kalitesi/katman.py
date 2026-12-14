"""Tam kapsamlı kontrol sonucunu analiz veritabanındaki dq_* tablolarına yazar.

View katmanı (sql/views.sql) bu tabloları kullanır: `dq_duzeltme`'deki değerleri ham değerin yerine koyar,
`dq_karantina`'daki açık ya da reddedilmiş kayıtları analizden çıkarır. Ham tablolar değişmez.
Tabloları views.sql oluşturur; bu modül yalnızca içeriklerini yazar.
"""

import sqlite3

from bakim.veri_kalitesi.motor import KontrolSonucu


def veritabanina_yaz(conn: sqlite3.Connection, sonuc: KontrolSonucu) -> None:
    """dq_* tablolarını bu koşunun sonucuyla baştan doldurur. Yalnızca `tam` kapsam (satır = rowid) yazılabilir."""
    if sonuc.kapsam != "tam":
        raise ValueError("Analiz veritabanına yalnızca tam kapsamlı koşu yazılır")
    for tablo in ("dq_karantina", "dq_duzeltme", "dq_bulgu"):
        conn.execute(f"DELETE FROM {tablo}")
    conn.executemany(
        "INSERT INTO dq_karantina VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (k.tablo, k.satir, k.kayit_id, ",".join(k.kurallar), k.detay, k.durum, k.karar_veren, sonuc.kosu_id)
            for k in sonuc.karantina
        ],
    )
    son_duzeltme = {(d.tablo, d.satir, d.kolon): d for d in sonuc.duzeltmeler}
    conn.executemany(
        "INSERT INTO dq_duzeltme VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (d.tablo, d.satir, d.kayit_id, d.kolon, d.eski_deger, d.yeni_deger, d.kaynak, d.kural_id,
             d.karar_veren, sonuc.kosu_id)
            for d in son_duzeltme.values()
        ],
    )
    conn.executemany(
        "INSERT INTO dq_bulgu VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(sonuc.kosu_id, b.kural_id, b.siddet, b.tablo, b.kayit_id, b.satir, b.detay) for b in sonuc.bulgular],
    )
