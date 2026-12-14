"""Herkese açık demo için koruma: şifre, günlük soru sınırı ve ilk açılışta veritabanı üretimi.

Ayarlar ortam değişkenlerinden okunur (Streamlit Cloud'da secrets olarak verilir):
- `DEMO_SIFRE`: boşsa şifre sorulmaz (yerel geliştirme).
- `DEMO_GUNLUK_LIMIT`: bütün ziyaretçiler için günlük toplam soru sınırı; 0 veya boşsa sınır yok.
- `DEMO_OTURUM_LIMIT`: tek tarayıcı oturumunda soru sınırı; 0 veya boşsa sınır yok.
"""

import hmac
import json
import os
import subprocess
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path

from bakim import config

KOTA_DOSYASI = Path(tempfile.gettempdir()) / "bakim_demo_kota.json"
_kilit = threading.Lock()


def _tam_sayi(ad: str) -> int:
    try:
        return max(int(os.getenv(ad, "0") or 0), 0)
    except ValueError:
        return 0


def sifre_gerekli() -> bool:
    return bool(os.getenv("DEMO_SIFRE"))


def sifre_dogru(girilen: str) -> bool:
    beklenen = os.getenv("DEMO_SIFRE", "")
    return bool(beklenen) and hmac.compare_digest(girilen.encode(), beklenen.encode())


def gunluk_limit() -> int:
    return _tam_sayi("DEMO_GUNLUK_LIMIT")


def oturum_limiti() -> int:
    return _tam_sayi("DEMO_OTURUM_LIMIT")


def _kota_oku(dosya: Path) -> dict[str, int]:
    try:
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in veri.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def bugun_kullanilan(dosya: Path | None = None, bugun: date | None = None) -> int:
    return _kota_oku(dosya or KOTA_DOSYASI).get((bugun or date.today()).isoformat(), 0)


def kota_kullan(dosya: Path | None = None, bugun: date | None = None, limit: int | None = None) -> bool:
    """Günlük sınır aşılmadıysa sayacı bir artırıp True döner."""
    dosya = dosya or KOTA_DOSYASI
    limit = gunluk_limit() if limit is None else limit
    anahtar = (bugun or date.today()).isoformat()
    with _kilit:
        sayac = _kota_oku(dosya)
        kullanilan = sayac.get(anahtar, 0)
        if limit and kullanilan >= limit:
            return False
        dosya.write_text(json.dumps({anahtar: kullanilan + 1}), encoding="utf-8")
        return True


def soru_reddi(oturumdaki_soru: int) -> str | None:
    """Soru sorulamayacaksa kullanıcıya gösterilecek nedeni, sorulabilecekse None döner."""
    limit = oturum_limiti()
    if limit and oturumdaki_soru >= limit:
        return f"Bu oturumda en fazla {limit} soru sorulabiliyor. Sayfayı yenileyip yeni bir oturum açabilirsiniz."
    if not kota_kullan():
        return "Demonun bugünkü soru sınırı doldu. Yarın tekrar deneyebilir ya da repodaki kurulum adımlarıyla yerelde çalıştırabilirsiniz."
    return None


def veritabani_hazirla() -> str | None:
    """Analiz veritabanı yoksa üretir; hata olursa açıklamasını döner."""
    if config.DB_PATH.exists():
        return None
    betik = config.ROOT / "scripts" / "build_db.py"
    sonuc = subprocess.run([sys.executable, str(betik)], cwd=config.ROOT, capture_output=True, text=True, timeout=300)
    if sonuc.returncode != 0 or not config.DB_PATH.exists():
        return (sonuc.stderr or sonuc.stdout or "build_db.py başarısız oldu.")[-2000:]
    return None
