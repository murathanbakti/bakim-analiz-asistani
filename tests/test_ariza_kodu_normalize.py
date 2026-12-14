import pytest

from bakim.ariza_kodu.normalize import katla, normalize_not, temiz_not, turkce_kucuk


def test_turkce_kucuk_harf():
    assert turkce_kucuk("ISI İZOLASYON") == "ısı izolasyon"


def test_katla_uzunlugu_korur_ve_i_harflerini_birlestirir():
    metin = "İzolasyon DÜŞÜK, KIŞI ıslak"
    katli = katla(metin)
    assert len(katli) == len(metin)
    assert katli == "izolasyon düşük, kişi islak"


@pytest.mark.parametrize(
    "ham",
    [
        "rulman kafesi kırık",
        "Acil çağrı - rulman kafesi kırık",
        "OPERATÖR BILDIRDI: RULMAN KAFESI KIRIK",
        "Gece vardiyası: rulman kafesi kırık. 2 kişi çalıştı.",
        "Vardiya devrinde fark edildi, rulman kafesi kırık. Takip edilecek.",
        "rulman kafesi kırık. Ustabaşı bilgilendirildi.",
        "rulman kafesi kırık. hat yeniden devreye alındı.",
        "rulman kafesi kırık - parça bekleniyor",
        "Acil çağrı - rulman kafesi kırık. Takip edilecek. - parça bekleniyor",
        "  rulman   kafesi kırık  ",
    ],
)
def test_kalip_ekler_ve_buyuk_harf_ayni_cekirdege_iner(ham):
    assert normalize_not(ham) == "rulman kafesi kirik"


def test_kisaltma_acilir():
    assert normalize_not("Gece vardiyası: rlmn dağılmış, yenisi takıldı") == "rulman dağilmiş, yenisi takildi"


def test_icerik_icindeki_kelimeler_silinmez():
    assert normalize_not("titreşim var ama kaynağı bulunamadı, izlemeye alındı. Takip edilecek.") == (
        "titreşim var ama kaynaği bulunamadi, izlemeye alindi"
    )
    assert normalize_not("hidrolik basınç 80 bara düşüyor, pompa contası yenilendi") == (
        "hidrolik basinç 80 bara düşüyor, pompa contasi yenilendi"
    )


def test_temiz_not_orijinal_harfleri_korur():
    assert temiz_not("OPERATÖR BILDIRDI: RULMAN KAFESI KIRIK. 2 KIŞI ÇALIŞTI.") == "RULMAN KAFESI KIRIK"
    assert temiz_not("Acil çağrı - kama yuvası açılmış, yeni kama işlendi") == "kama yuvası açılmış, yeni kama işlendi"


@pytest.mark.parametrize("bos", [None, "", "   ", "Takip edilecek."])
def test_bos_veya_yalnizca_kalip_not(bos):
    assert isinstance(normalize_not(bos), str)
    assert isinstance(temiz_not(bos), str)
