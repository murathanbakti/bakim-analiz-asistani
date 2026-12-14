"""Herkese açık demo için koruma: şifre, günlük soru sınırı ve ilk açılışta veritabanı üretimi.

Ayarlar ortam değişkenlerinden okunur (Streamlit Cloud'da secrets olarak verilir):
- `DEMO_SIFRE`: boşsa şifre sorulmaz (yerel geliştirme).
- `DEMO_GUNLUK_LIMIT`: bütün ziyaretçiler için günlük toplam soru sınırı; 0 veya boşsa sınır yok.
- `DEMO_OTURUM_LIMIT`: tek tarayıcı oturumunda soru sınırı; 0 veya boşsa sınır yok. Sayfa yenilenince
  sıfırlanır; bir güvenlik kontrolü değil, kolaylık sınırıdır.

Şifre repoda açık yazdığı için erişim kontrolü sayılmaz. Maliyeti sınırlayan asıl korumalar günlük soru
kotası, soru başına token ve sorgu sınırları ve LLM sağlayıcısındaki harcama sınırıdır.
"""

import fcntl
import hmac
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from datetime import date
from pathlib import Path

from bakim import config

KOTA_DOSYASI = config.ROOT / "outputs" / "demo_kota.json"
_kilit = threading.Lock()

SIFRE_OTURUM_DENEME = 5
SIFRE_GENEL_DAKIKA_SINIRI = 20
SIFRE_AZAMI_BEKLEME_SN = 8.0
_basarisiz_denemeler: deque[float] = deque()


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


def sifre_bekleme_sn(basarisiz: int) -> float:
    """`basarisiz`. hatalı denemeden sonra beklenecek süre: 1, 2, 4, 8, 8… saniye."""
    return min(2.0 ** max(basarisiz - 1, 0), SIFRE_AZAMI_BEKLEME_SN)


def basarisiz_sifre_kaydet(simdi: float | None = None) -> None:
    """Süreç genelindeki hatalı deneme sayacına bir kayıt ekler (bütün ziyaretçiler için ortak)."""
    with _kilit:
        _basarisiz_denemeler.append(time.monotonic() if simdi is None else simdi)


def sifre_kilitli(simdi: float | None = None) -> bool:
    """Son bir dakikada süreç genelinde `SIFRE_GENEL_DAKIKA_SINIRI` hatalı deneme olduysa True."""
    simdi = time.monotonic() if simdi is None else simdi
    with _kilit:
        while _basarisiz_denemeler and simdi - _basarisiz_denemeler[0] > 60:
            _basarisiz_denemeler.popleft()
        return len(_basarisiz_denemeler) >= SIFRE_GENEL_DAKIKA_SINIRI


def gunluk_limit() -> int:
    return _tam_sayi("DEMO_GUNLUK_LIMIT")


def oturum_limiti() -> int:
    return _tam_sayi("DEMO_OTURUM_LIMIT")


def _kota_oku(dosya: Path) -> dict[str, int] | None:
    """Kota dosyasını okur. Dosya yoksa boş sözlük, bozuksa None döner."""
    try:
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in veri.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def _kota_yaz(dosya: Path, sayac: dict[str, int]) -> None:
    """Önce geçici dosyaya yazar, sonra tek adımda yerine koyar; yarım kalan yazma kotayı bozmaz."""
    tanimlayici, gecici = tempfile.mkstemp(dir=dosya.parent, prefix=".kota-")
    try:
        with os.fdopen(tanimlayici, "w", encoding="utf-8") as f:
            json.dump(sayac, f)
        os.replace(gecici, dosya)
    except BaseException:
        Path(gecici).unlink(missing_ok=True)
        raise


def bugun_kullanilan(dosya: Path | None = None, bugun: date | None = None) -> int:
    sayac = _kota_oku(dosya or KOTA_DOSYASI)
    if sayac is None:
        return gunluk_limit()
    return sayac.get((bugun or date.today()).isoformat(), 0)


def kota_kullan(dosya: Path | None = None, bugun: date | None = None, limit: int | None = None) -> bool:
    """Günlük sınır aşılmadıysa sayacı bir artırıp True döner.

    Dosya bozuksa kota o gün için dolmuş sayılır (fail-closed); ertesi gün yeniden açılır.
    """
    dosya = dosya or KOTA_DOSYASI
    limit = gunluk_limit() if limit is None else limit
    anahtar = (bugun or date.today()).isoformat()
    dosya.parent.mkdir(parents=True, exist_ok=True)
    with _kilit, open(dosya.with_name(dosya.name + ".lock"), "a") as kilit_dosyasi:
        fcntl.flock(kilit_dosyasi, fcntl.LOCK_EX)
        sayac = _kota_oku(dosya)
        if sayac is None:
            if limit:
                _kota_yaz(dosya, {anahtar: limit})
                return False
            sayac = {}
        kullanilan = sayac.get(anahtar, 0)
        if limit and kullanilan >= limit:
            return False
        _kota_yaz(dosya, {anahtar: kullanilan + 1})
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
