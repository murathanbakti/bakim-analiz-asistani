"""Arıza kodu boş iş emirleri için kod tahmini ve doğruluk ölçümü.

Kullanım:
    uv run python scripts/predict_codes.py            # .env'de LLM ayarı varsa LLM yöntemleri de koşar
    uv run python scripts/predict_codes.py --llm-yok  # yalnızca LLM'siz yöntemler

LLM cevapları outputs/ariza_kodu_llm_onbellek.json dosyasında saklanır; tekrar koşu API'ye gitmez.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bakim import config
from bakim.ariza_kodu.llm_siniflandirici import LLMSiniflandirici
from bakim.ariza_kodu.pipeline import Ayarlar, degerlendir, tahmin_et
from bakim.ariza_kodu.rapor import yaz
from bakim.ariza_kodu.veri import yukle
from bakim.llm import baglanti_ayarlari, get_client, get_model, ozel_uc

CIKTI = ROOT / "outputs"
ONBELLEK = CIKTI / "ariza_kodu_llm_onbellek.json"
ARIZA_KODU_MODELI = "gemini-3.8-flash"


def llm_ayarli() -> bool:
    """LLM ucu kullanılabilir mi (değer yazdırılmaz): `LLM_URL` tanımlı ya da Gemini anahtarı var."""
    return ozel_uc() or bool(baglanti_ayarlari()["api_key"])


def ariza_kodu_modeli() -> str:
    """Gemini'de ölçülen model sabit; `LLM_URL` ile başka uca gidildiğinde o ucun modeli."""
    return get_model() if ozel_uc() else ARIZA_KODU_MODELI


def argumanlar() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--llm-yok", action="store_true", help="LLM yöntemlerini koşma")
    parser.add_argument("--grup-basina", type=int, default=4, help="LLM alt kümesinde çekirdek ifade başına satır")
    parser.add_argument("--oy", type=int, default=3, help="LLM'in her not için örnekleme sayısı")
    return parser.parse_args()


def main() -> int:
    args = argumanlar()
    if not config.DB_PATH.exists():
        print("Veritabanı yok; önce `uv run python scripts/build_db.py` çalıştırın.")
        return 1

    ayarlar = Ayarlar(grup_basina=args.grup_basina, oy_sayisi=args.oy)
    kod_tablosu, etiketli, etiketsiz = yukle()
    print(f"etiketli arıza: {len(etiketli)}, kodu boş arıza: {len(etiketsiz)}")

    sinif = None
    if args.llm_yok:
        print("LLM yöntemleri --llm-yok ile kapatıldı.")
    elif not llm_ayarli():
        print("LLM ayarı tanımlı değil; yalnızca LLM'siz yöntemler koşuluyor.")
    else:
        sinif = LLMSiniflandirici(get_client(), ariza_kodu_modeli(), kod_tablosu, oy_sayisi=ayarlar.oy_sayisi, onbellek_yolu=ONBELLEK)

    d = degerlendir(kod_tablosu, etiketli, ayarlar, sinif)
    tahmin = tahmin_et(kod_tablosu, etiketli, etiketsiz, d.secilen, ayarlar, sinif)
    yollar = yaz(d, tahmin, CIKTI)

    for yontem, m in d.ozet.items():
        tum = d.tum_ozet.get(yontem)
        ek = f"  | tüm veri acc={tum['accuracy']:.3f} macroF1={tum['macro_f1']:.3f}" if tum else ""
        print(f"{yontem:15s} karşılaştırma acc={m['accuracy']:.3f} macroF1={m['macro_f1']:.3f}{ek}")
    print(f"sızıntılı referans (rastgele bölme) acc={d.sizintili_dogruluk:.3f}")
    print(f"seçilen: {d.secilen}, kodu model seçer; insan onayı yalnızca mantıksal kontrollerde")
    print(f"insan onayına giden: {int(tahmin['insan_onayi'].sum())}/{len(tahmin)}")
    if sinif is not None:
        durum = sinif.durum()
        print(
            f"LLM: yeni çağrı {durum['yeni_cagri']}, önbellekten {durum['onbellekten']},"
            f" hata {durum['hata']} {durum['hata_turleri']}, durduruldu={durum['durduruldu']}, token {durum['kullanim']}"
        )
        print(f"LLM cevap oranı: {d.llm['cevap_orani']}, karşılaştırma kümesi: {len(d.karsilastirma)}")
        if durum["hata"]:
            print("Bazı LLM çağrıları başarısız; başarılı cevaplar önbellekte, script tekrar çalıştırılınca yalnızca eksikler istenir.")
    print(tahmin["yontem"].value_counts().to_string())
    for yol in yollar.values():
        print(f"-> {yol.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
