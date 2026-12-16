"""Ham bakim.db'den analiz veritabanını üretir: ham tablolar + veri kalitesi katmanı + temiz view katmanı.

Kullanım:
    uv run python scripts/build_db.py
    uv run python scripts/build_db.py --parti data/incoming/2026-07 --cikti data/processed/demo_2026_07.db

`--parti` yeni partinin ham satırlarını yalnızca üretilen kopyaya ekler; data/raw değişmez.
Kurallar her derlemede koşar: karantinadaki kayıtlar view'lardan dışlanır, düzeltmeler view'larda uygulanır,
rapor reports/veri_kalitesi_raporu.md'ye, koşu data/kalite/kalite_gecmisi.db'ye yazılır.
"""

import argparse
import csv
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bakim import veri_kalitesi as vk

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
                0 if str(r.get("insan_onayi", "True")).strip().lower() in ("false", "0") else 1,
            )
            for r in csv.DictReader(f)
        ]
    conn.executemany("INSERT OR REPLACE INTO ariza_kodu_tahmin VALUES (?, ?, ?, ?, ?)", rows)
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cikti", type=Path, default=OUT_DB, help="Üretilecek analiz veritabanı")
    parser.add_argument("--parti", type=Path, action="append", default=[], help="Kopyaya eklenecek yeni parti")
    args = parser.parse_args()
    out_db = args.cikti.resolve()

    out_db.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_db.with_suffix(".tmp")
    shutil.copyfile(RAW_DB, tmp)
    conn = sqlite3.connect(tmp)
    for parti in args.parti:
        print(f"parti {parti}: {vk.parti_ekle(conn, parti)}")
    conn.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
    n_pred = load_predictions(conn)
    conn.commit()

    sonuc = vk.kontrol_et(vk.tam_veri(tmp), kararlar=vk.kararlari_oku(vk.KARARLAR_CSV))
    vk.veritabanina_yaz(conn, sonuc)
    conn.commit()
    vk.gecmise_yaz(sonuc, vk.GECMIS_DB)
    vk.rapor_yaz(sonuc, vk.RAPOR_MD, vk.GECMIS_DB)

    checks = {
        "v_is_emirleri": "SELECT COUNT(*) FROM v_is_emirleri",
        "mukerrer": "SELECT COUNT(*) FROM v_mukerrer_is_emirleri",
        "zaman_tutarsiz": "SELECT COUNT(*) FROM v_is_emirleri WHERE zaman_tutarsiz = 1",
        "kodu_eksik_ariza": "SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_tipi='Arıza' AND ariza_kodu IS NULL",
        "v_parca_kullanim": "SELECT COUNT(*) FROM v_parca_kullanim",
        "karantina": "SELECT COUNT(*) FROM dq_karantina WHERE durum IN ('acik', 'reddedildi')",
        "duzeltme": "SELECT COUNT(*) FROM dq_duzeltme",
    }
    for name, sql in checks.items():
        print(f"{name}: {conn.execute(sql).fetchone()[0]}")
    print(f"yuklenen_tahmin: {n_pred}")
    print(f"veri_kalitesi: {sonuc.kosu_id}, alarm {len(sonuc.alarmlar)} -> {vk.RAPOR_MD.relative_to(ROOT)}")
    conn.close()
    tmp.replace(out_db)
    print(f"-> {out_db.relative_to(ROOT) if out_db.is_relative_to(ROOT) else out_db}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
