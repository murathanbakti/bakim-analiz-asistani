"""Ham bakim.db'den analiz veritabanını üretir: ham tablolar + temiz view katmanı.

Kullanım: uv run python scripts/build_db.py
"""

import csv
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DB = ROOT / "data" / "raw" / "bakim.db"
OUT_DB = ROOT / "data" / "processed" / "bakim_analiz.db"
VIEWS_SQL = ROOT / "sql" / "views.sql"
PREDICTIONS_CSV = ROOT / "outputs" / "ariza_kodu_tahminleri.csv"


def load_predictions(conn: sqlite3.Connection) -> int:
    if not PREDICTIONS_CSV.exists():
        return 0
    with PREDICTIONS_CSV.open(encoding="utf-8") as f:
        rows = [
            (
                r["is_emri_id"],
                r["tahmin_edilen_kod"],
                float(r["guven_skoru"]) if r.get("guven_skoru") else None,
                r.get("yontem") or None,
            )
            for r in csv.DictReader(f)
        ]
    conn.executemany("INSERT OR REPLACE INTO ariza_kodu_tahmin VALUES (?, ?, ?, ?)", rows)
    return len(rows)


def main() -> int:
    OUT_DB.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT_DB.with_suffix(".tmp")
    shutil.copyfile(RAW_DB, tmp)
    conn = sqlite3.connect(tmp)
    conn.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
    n_pred = load_predictions(conn)
    conn.commit()

    checks = {
        "v_is_emirleri": "SELECT COUNT(*) FROM v_is_emirleri",
        "mukerrer": "SELECT COUNT(*) FROM v_mukerrer_is_emirleri",
        "zaman_tutarsiz": "SELECT COUNT(*) FROM v_is_emirleri WHERE zaman_tutarsiz = 1",
        "kodu_eksik_ariza": "SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_tipi='Arıza' AND ariza_kodu IS NULL",
        "v_parca_kullanim": "SELECT COUNT(*) FROM v_parca_kullanim",
    }
    for name, sql in checks.items():
        print(f"{name}: {conn.execute(sql).fetchone()[0]}")
    print(f"yuklenen_tahmin: {n_pred}")
    conn.close()
    tmp.replace(OUT_DB)
    print(f"-> {OUT_DB.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
