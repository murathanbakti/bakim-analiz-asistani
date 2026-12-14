"""Veri kalitesi kurallarını yeni bir partide ya da mevcut veritabanının tamamında koşar.

Kullanım:
    uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07
    uv run python scripts/veri_kontrol.py --tam
    uv run python scripts/veri_kontrol.py --parti yeni.sqlite --referans data/raw/bakim.db --sert

Kaynak veri yalnızca okunur. Çıktılar: terminal özeti, reports/veri_kalitesi_raporu.md ve
data/kalite/kalite_gecmisi.db'deki koşu kaydı (trend ve alarmlar için).
`--sert` karantina ya da alarm varsa 1 ile çıkar (zamanlanmış iş / CI için).
"""

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from rich.console import Console

from bakim import config
from bakim import veri_kalitesi as vk


def varsayilan_referans() -> Path:
    return config.DB_PATH if config.DB_PATH.exists() else config.RAW_DB_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kapsam = parser.add_mutually_exclusive_group(required=True)
    kapsam.add_argument("--parti", type=Path, help="CSV klasörü ya da SQLite dosyası")
    kapsam.add_argument("--tam", action="store_true", help="Referans veritabanının tamamını kontrol et")
    parser.add_argument("--referans", type=Path, default=None, help="Mevcut veri (varsayılan: analiz veritabanı)")
    parser.add_argument("--katalog", type=Path, default=None, help="Kural kataloğu (varsayılan: kurallar.yaml)")
    parser.add_argument("--kararlar", type=Path, default=vk.KARARLAR_CSV)
    parser.add_argument("--gecmis", type=Path, default=vk.GECMIS_DB)
    parser.add_argument("--rapor", type=Path, default=vk.RAPOR_MD)
    parser.add_argument("--bugun", type=date.fromisoformat, default=None, help="Gelecek tarih kontrolü için gün")
    parser.add_argument("--gecmise-yazma", action="store_true", help="Koşuyu geçmişe kaydetme (deneme)")
    parser.add_argument("--sert", action="store_true", help="Karantina ya da alarm varsa 1 ile çık")
    args = parser.parse_args()

    referans = args.referans or varsayilan_referans()
    alan = vk.tam_veri(referans, vk.TAHMIN_CSV) if args.tam else vk.parti(args.parti, referans, vk.TAHMIN_CSV)
    try:
        sonuc = vk.kontrol_et(
            alan,
            katalog=vk.katalog_yukle(args.katalog),
            kararlar=vk.kararlari_oku(args.kararlar),
            bugun=args.bugun,
        )
    finally:
        alan.kapat()

    if not args.gecmise_yazma:
        vk.gecmise_yaz(sonuc, args.gecmis)
    vk.rapor_yaz(sonuc, args.rapor, None if args.gecmise_yazma else args.gecmis)

    console = Console()
    vk.konsola_yaz(sonuc, console)
    console.print(f"\nRapor: {args.rapor}")
    if args.sert and (sonuc.dislanan() or sonuc.dislanan("parca_kullanim") or sonuc.alarmlar):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
