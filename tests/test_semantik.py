import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bakim import config  # noqa: E402
from bakim.db import connect_readonly  # noqa: E402
from bakim.guard import guvenli_baglanti  # noqa: E402
from bakim.semantik import ParametreHatasi, artis_testi, metrik_hesapla, odak_adaylari, stok_durumu, varlik_bul  # noqa: E402
from bakim.semantik.analizler import bh, binom_ust_kuyruk  # noqa: E402
from bakim.semantik.metrikler import donem_coz, meta_oku  # noqa: E402
from eval.altin import _yuvarla, satir_sozlukleri, sorgu_calistir  # noqa: E402
from eval.sorular import sorulari_yukle  # noqa: E402

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="Önce scripts/build_db.py çalıştırılmalı")

SORULAR = {s["id"]: s for s in sorulari_yukle()}


@pytest.fixture(scope="module")
def conn():
    baglanti = guvenli_baglanti()
    yield baglanti
    baglanti.close()


@pytest.fixture(scope="module")
def ham():
    baglanti = connect_readonly()
    yield baglanti
    baglanti.close()


def altin(ham, soru_id: str, ad: str = "ana") -> list[dict]:
    return satir_sozlukleri(sorgu_calistir(ham, SORULAR[soru_id]["altin"]["sorgular"][ad]))


def satirlar(adim) -> list[dict]:
    assert adim.hata is None, adim.hata
    assert adim.sql.strip()
    return [{k: _yuvarla(v) for k, v in zip(adim.kolonlar, s)} for s in adim.satirlar]


def tek(sonuc) -> list[dict]:
    assert len(sonuc) == 1
    return satirlar(sonuc[0])


def ayni(arac: list[dict], beklenen: list[dict], kolonlar: list[str], anahtar: str | None = None, ilk: int | None = None):
    if anahtar:
        arac = sorted(arac, key=lambda s: str(s[anahtar]))
        beklenen = sorted(beklenen, key=lambda s: str(s[anahtar]))
    if ilk:
        arac, beklenen = arac[:ilk], beklenen[:ilk]
    assert len(arac) == len(beklenen)
    assert [[s[k] for k in kolonlar] for s in arac] == [[s[k] for k in kolonlar] for s in beklenen]


def test_a1_en_cok_durus_yapan_5_ekipman(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "durus", "kirilim": ["ekipman"], "filtreler": {"tesis": ["Sıcak Haddehane"]},
                                      "donem": "2025", "ilk_n": 5}))
    ayni(sonuc, altin(ham, "A1"), ["ekipman_id", "ekipman_adi", "hat", "toplam_durus_dk", "ariza_sayisi"], ilk=5)


def test_a2_mttr(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "mttr", "filtreler": {"ekipman_tipi": ["Pompa"], "kritiklik": ["A"]}}))
    ayni(sonuc, altin(ham, "A2"), ["mttr_saat", "ariza_sayisi", "ort_bekleme_dk", "ort_onarim_dk"])


def test_a3_parca_maliyeti(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "parca_maliyeti", "kirilim": ["ekipman"], "donem": "2026-Q1", "ilk_n": 5}))
    ayni(sonuc, altin(ham, "A3"), ["ekipman_id", "ekipman_adi", "parca_maliyeti_tl"], ilk=5)


def test_a4_acik_arizalar_kritiklik(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "ariza_sayisi", "kirilim": ["kritiklik"],
                                      "filtreler": {"durum": ["Açık", "Beklemede"]}}))
    ayni(sonuc, altin(ham, "A4"), ["kritiklik", "ariza_sayisi"], anahtar="kritiklik")


@pytest.mark.parametrize("tahminli, ad", [(False, "ana"), (True, "tahminli")])
def test_a5_kategori_durus(conn, ham, tahminli, ad):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "durus", "kirilim": ["kategori"], "donem": "2025", "tahminli_kod": tahminli}))
    ayni(sonuc, altin(ham, "A5", ad), ["ariza_kategorisi", "toplam_durus_dk", "ariza_sayisi"], anahtar="ariza_kategorisi")


def test_a6_planli_pay(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "planli_pay", "kirilim": ["tesis"]}))
    ayni(sonuc, altin(ham, "A6"), ["tesis", "planli_bakim", "toplam_is_emri", "planli_pay_yuzde"], anahtar="tesis")


def test_b7_odak_adaylari_bagimsiz_sql_ile_ayni(conn, ham):
    sonuc = tek(odak_adaylari(conn, {"filtreler": {"tesis": ["Sıcak Haddehane"]}, "n": 50}))
    beklenen = altin(ham, "B7", "adaylar")
    assert len(sonuc) == len(beklenen) == 40
    ayni(sonuc, beklenen, ["ekipman_id", "ekipman_adi", "hat", "kritiklik", "son12_durus_dk", "son6_durus_dk",
                           "onceki6_durus_dk", "durus_degisim_dk", "durus_sirasi", "artis_sirasi"])


def test_b7_odak_adaylari_skor_ve_agirlik_icermez(conn):
    adim = odak_adaylari(conn, {"filtreler": {"tesis": ["Sıcak Haddehane"]}})[0]
    metin = (adim.sql + " ".join(adim.kolonlar)).lower()
    for yasak in ("skor", "puan", "0.4", "0.3", "0.6", "max("):
        assert yasak not in metin
    sonuc = satirlar(adim)
    assert [s["ekipman_adi"] for s in sonuc[:3]] == ["Finiş Hadde Redüktör 4", "Finiş Hadde Rulo 2", "Finiş Hadde Redüktör 8"]
    artanlar = sorted(sonuc, key=lambda s: s["artis_sirasi"])[:3]
    assert [s["ekipman_adi"] for s in artanlar] == ["Finiş Hadde Redüktör 8", "Kaba Hadde Pompa 7", "Tav Fırını Redüktör 5"]
    r8 = next(s for s in sonuc if s["ekipman_adi"] == "Finiş Hadde Redüktör 8")
    assert r8["durus_degisim_kati"] == pytest.approx(round(4976 / 1458, 2))


def test_odak_adaylari_n_iki_siralamada_da_uygulanir(conn):
    sonuc = tek(odak_adaylari(conn, {"filtreler": {"tesis": ["Sıcak Haddehane"]}, "n": 1}))
    assert [s["ekipman_adi"] for s in sonuc] == ["Finiş Hadde Redüktör 4", "Finiş Hadde Redüktör 8"]


def test_b8_artis_sayilari_tesis_duzeyi(conn, ham):
    ceyrek, genel, tesis, *alt = artis_testi(conn, {"metrik": "ariza_sayisi", "filtreler": {"ariza_kodu": ["M01"]}, "duzey": "tesis"})
    ayni(satirlar(ceyrek), altin(ham, "B8", "ceyreklik"), ["ceyrek", "ariza_sayisi"])
    ayni(satirlar(genel), altin(ham, "B8", "yillik"), ["h1_2025", "h2_2025", "h1_2026"])
    arac = [dict(s, degisim_yuzde=s["yillik_degisim_yuzde"]) for s in satirlar(tesis)]
    ayni(arac, altin(ham, "B8", "tesis_yariyil"), ["tesis", "h1_2025", "h2_2025", "h1_2026", "degisim_yuzde"], anahtar="tesis")
    anlamli = {s["tesis"] for s in arac if s["yorum"].startswith("anlamlı artış")}
    assert anlamli == {"Sıcak Haddehane"}
    assert satirlar(genel)[0]["yorum"].startswith("anlamlı artış")
    assert len(alt) == 1 and "alt düzey: hat, yalnız Sıcak Haddehane" in alt[0].amac
    hatlar = satirlar(alt[0])
    assert {s["tesis"] for s in hatlar} == {"Sıcak Haddehane"}
    assert {s["hat"] for s in hatlar if s["yorum"].startswith("anlamlı artış")} == {"Finiş Hadde"}


def test_b8_artis_sayilari_hat_duzeyi_ve_bekci_bulgusu(conn, ham):
    _, _, hat, *_ = artis_testi(conn, {"filtreler": {"ariza_kodu": ["M01"], "tesis": ["Sıcak Haddehane"]}, "duzey": "hat"})
    arac = [dict(s, degisim_yuzde=s["yillik_degisim_yuzde"]) for s in satirlar(hat)]
    ayni(arac, altin(ham, "B8", "hat_yariyil"), ["hat", "h1_2025", "h2_2025", "h1_2026", "degisim_yuzde"], anahtar="hat")
    finis = next(s for s in arac if s["hat"] == "Finiş Hadde")
    assert round((finis["h1_2025"] + finis["h2_2025"]) / 12, 1) == 5.2
    assert round(finis["h1_2026"] / 6, 1) == 10.7
    assert finis["oran"] == pytest.approx(2.05, abs=0.01)
    assert finis["q_artis"] < 0.05 and finis["yorum"].startswith("anlamlı artış")
    assert arac[0]["hat"] == "Finiş Hadde"


def test_artis_testi_gun_agirlikli_beklenen(conn):
    _, genel = artis_testi(conn, {"filtreler": {"ariza_kodu": ["M01"]}, "duzey": "genel"})
    s = satirlar(genel)[0]
    assert s["taban_hizinda_beklenen"] == round((s["h1_2025"] + s["h2_2025"]) * 181 / 365, 1)
    assert s["p_artis"] == pytest.approx(binom_ust_kuyruk(s["h1_2026"], s["h1_2025"] + s["h2_2025"] + s["h1_2026"], 181 / 546), rel=0.01)
    assert "181 gün" in genel.amac and "184 gün" in genel.amac


def test_d1_mtbf(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "mtbf", "filtreler": {"ekipman": ["Finiş Hadde Redüktör 4"]}}))
    ayni(sonuc, altin(ham, "D1"), ["mtbf_saat", "mtbf_gun", "ariza_sayisi"])


@pytest.mark.parametrize("donem", ["2026-H1", "son_6_ay", "2026"])
def test_d2_ekip_is_yuku(conn, ham, donem):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "iscilik", "kirilim": ["ekip"], "donem": donem}))
    ayni(sonuc, altin(ham, "D2"), ["ekip", "is_emri_sayisi", "iscilik_saat"], anahtar="ekip")


def test_d3_stok(conn, ham):
    sonuc = tek(stok_durumu(conn, {}))
    ayni(sonuc, altin(ham, "D3"), ["malzeme_kodu", "malzeme_adi", "stok_adedi", "son6ay_kullanim", "stok_orani", "stok_yeterlilik_gun"])


def test_stok_ufku_ve_malzeme_kodu(conn):
    sonuc = tek(stok_durumu(conn, {"malzemeler": ["MLZ-1001", "Rulman 22320 E"], "ufuk_gun": 92}))
    assert [s["malzeme_kodu"] for s in sonuc] == ["MLZ-1001", "MLZ-1002"]
    for s in sonuc:
        assert s["ufka_yeterli"] == ("yeter" if s["stok_yeterlilik_gun"] >= 92 else "yetmez")
        assert s["ufuk_ihtiyac"] == round(s["son6ay_kullanim"] * 92 / 181, 1)


@pytest.mark.parametrize("tahminli, ad", [(False, "ana"), (True, "tahminli")])
def test_d4_kritiklik_kategori(conn, ham, tahminli, ad):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "ariza_sayisi", "kirilim": ["kategori"], "filtreler": {"kritiklik": ["A"]},
                                      "tahminli_kod": tahminli}))
    ayni(sonuc, altin(ham, "D4", ad), ["ariza_kategorisi", "ariza_sayisi", "toplam_durus_dk"], anahtar="ariza_kategorisi")


def test_d5_tekrarlayan_ariza(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "tekrar", "donem": "2026-H1", "ilk_n": 3}))
    ayni(sonuc, altin(ham, "D5"), ["ekipman_id", "ekipman_adi", "ariza_kodu", "tekrar_sayisi"], ilk=3)


def test_z1_hat_durus_artisi(conn, ham):
    _, _, hat = artis_testi(conn, {"metrik": "durus", "duzey": "hat"})
    arac = [dict(s, h1_2025_durus_dk=s["h1_2025"], h1_2026_durus_dk=s["h1_2026"], durus_artisi_dk=s["yillik_fark"])
            for s in satirlar(hat)]
    kolonlar = ["hat", "tesis", "h1_2025_durus_dk", "h1_2026_durus_dk", "durus_artisi_dk"]
    beklenen = altin(ham, "Z1")
    ayni(arac, beklenen, kolonlar)
    for a, b in zip(arac, beklenen):
        assert a["yillik_degisim_yuzde"] == pytest.approx(b["artis_yuzde"], abs=0.1)
    assert "p_artis" not in hat.kolonlar


def test_z2_tahminli_kod(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "ariza_sayisi", "filtreler": {"ariza_kodu": ["M01"]}, "donem": "2025",
                                      "tahminli_kod": True}))
    assert sonuc[0]["ariza_sayisi"] == altin(ham, "Z2")[0]["tahminli_m01"]


def test_z4_durussuz_oran(conn, ham):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "durussuz_oran", "kirilim": ["tesis"]}))
    ayni(sonuc, altin(ham, "Z4"), ["tesis", "ariza_sayisi", "durussuz_ariza", "durussuz_oran_yuzde"], anahtar="tesis")


def test_iki_kirilim_ve_oncelik_filtresi(conn):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "ort_bekleme", "kirilim": ["tesis", "ceyrek"],
                                      "filtreler": {"oncelik": [1]}}))
    assert sonuc and set(sonuc[0]) >= {"tesis", "ceyrek", "ort_bekleme_saat", "kayit_sayisi"}
    assert [(s["tesis"], s["ceyrek"]) for s in sonuc] == sorted((s["tesis"], s["ceyrek"]) for s in sonuc)


def test_ekipman_tipi_parca_metriginde_birlesimle_calisir(conn):
    sonuc = tek(metrik_hesapla(conn, {"metrik": "parca_adedi", "kirilim": ["malzeme"], "filtreler": {"ekipman_tipi": ["Pompa"]},
                                      "ilk_n": 3}))
    assert len(sonuc) == 3 and all(s["parca_adedi"] > 0 for s in sonuc)


@pytest.mark.parametrize(
    "argumanlar, parca",
    [
        ({"metrik": "verimlilik"}, "ariza_sayisi, durus"),
        ({"metrik": "durus", "kirilim": ["vardiya"]}, "İzinli değerler"),
        ({"metrik": "durus", "kirilim": ["tesis", "hat", "ay"]}, "en fazla 2"),
        ({"metrik": "durus", "filtreler": {"tesis": ["Sicak Hadehane"]}}, "Sıcak Haddehane, Yardımcı Tesisler"),
        ({"metrik": "durus", "filtreler": {"ekipman": ["Finis Hadde Reduktor 44"]}}, "varlik_bul"),
        ({"metrik": "durus", "filtreler": {"vardiya": ["gece"]}}, "İzinli filtreler"),
        ({"metrik": "durus", "donem": "geçen yaz"}, "son_6_ay"),
        ({"metrik": "durus", "donem": "2024"}, "veri aralığının"),
        ({"metrik": "parca_maliyeti", "filtreler": {"ekip": ["Otomasyon"]}}, "İzinli filtreler"),
        ({"metrik": "parca_maliyeti", "tahminli_kod": True}, "yalnızca iş emri"),
        ({"metrik": "durus", "ilk_n": 500}, "1–100"),
    ],
)
def test_gecersiz_parametre_izinli_degerleri_soyler(conn, argumanlar, parca):
    with pytest.raises(ParametreHatasi) as hata:
        metrik_hesapla(conn, argumanlar)
    assert parca in str(hata.value)


def test_analiz_araclarinda_gecersiz_parametre(conn):
    with pytest.raises(ParametreHatasi, match="genel, tesis, hat, ekipman"):
        artis_testi(conn, {"duzey": "ulke"})
    with pytest.raises(ParametreHatasi, match="İzinli filtreler"):
        odak_adaylari(conn, {"filtreler": {"ekip": ["Otomasyon"]}})
    with pytest.raises(ParametreHatasi, match="1–730"):
        stok_durumu(conn, {"ufuk_gun": -5})
    with pytest.raises(ParametreHatasi, match="'metin' ya da 'tur'"):
        varlik_bul(conn, {})


def test_filtre_degeri_turkce_katlanarak_kabul_edilir(conn):
    a = tek(metrik_hesapla(conn, {"metrik": "ariza_sayisi", "filtreler": {"tesis": ["sicak haddehane"], "ekipman": ["EKP-0054"]}}))
    b = tek(metrik_hesapla(conn, {"metrik": "ariza_sayisi", "filtreler": {"tesis": ["Sıcak Haddehane"],
                                                                         "ekipman": ["Finiş Hadde Redüktör 4"]}}))
    assert a == b


def test_filtre_degeri_tirnakli_sql_enjeksiyonu_calismaz(conn):
    with pytest.raises(ParametreHatasi):
        metrik_hesapla(conn, {"metrik": "durus", "filtreler": {"tesis": ["x') OR 1=1 --"]}})


def test_donem_cozumu(conn):
    meta = meta_oku(conn)
    assert (donem_coz("2026", meta).bas, donem_coz("2026", meta).bit) == ("2026-01-01", "2026-07-01")
    assert (donem_coz("son_6_ay", meta).bas, donem_coz("son_6_ay", meta).bit) == ("2026-01-01", "2026-07-01")
    assert (donem_coz("onceki_6_ay", meta).bas, donem_coz("onceki_6_ay", meta).bit) == ("2025-07-01", "2026-01-01")
    assert (donem_coz("2025-Q4", meta).bas, donem_coz("2025-Q4", meta).bit) == ("2025-10-01", "2026-01-01")
    ozel = donem_coz("2025-03-01/2025-05-31", meta)
    assert (ozel.bas, ozel.bit, ozel.gun) == ("2025-03-01", "2025-06-01", 92)
    assert donem_coz("", meta).gun == 546


def test_mtbf_kirpilan_donem_uzunluguyla_hesaplanir(conn):
    yil = tek(metrik_hesapla(conn, {"metrik": "mtbf", "donem": "2026"}))[0]
    assert yil["mtbf_saat"] == round(181 * 24 / yil["ariza_sayisi"], 2)


def test_varlik_bul_yazim_hatasi_ve_kod(conn):
    def bul(**a):
        return [(s["tur"], s["deger"], s["eslesmeyen_kelime"] + s["harf_farki"] + s["fazla_kelime"]) for s in tek(varlik_bul(conn, a))]

    assert bul(metin="sicak hadehanede")[0][:2] == ("tesis", "Sıcak Haddehane")
    assert bul(metin="EKP-0054") == [("ekipman", "Finiş Hadde Redüktör 4", 0)]
    assert bul(metin="M01") == [("ariza_kodu", "M01", 0)]
    rulman = tek(varlik_bul(conn, {"metin": "rulman", "tur": "malzeme"}))
    assert {s["deger"] for s in rulman if s["eslesmeyen_kelime"] == 0 and s["harf_farki"] == 0} == {"Rulman 6312-2RS", "Rulman 22320 E"}
    assert bul(metin="finiş hadde")[0] == ("hat", "Finiş Hadde", 0)
    assert bul(metin="elektirk bakım", tur="ekip")[0][1] == "Elektrik Bakım"


def test_varlik_bul_sayilari_duzeltmez(conn):
    sonuc = tek(varlik_bul(conn, {"metin": "Finiş Hadde Redüktör 99", "tur": "ekipman"}))
    assert sonuc and all(s["eslesmeyen_kelime"] >= 1 for s in sonuc)


def test_varlik_bul_bos_metin_turu_listeler(conn):
    sonuc = tek(varlik_bul(conn, {"tur": "ekip"}))
    assert [s["deger"] for s in sonuc] == ["Elektrik Bakım", "Mekanik Bakım", "Otomasyon"]


def test_binom_ve_bh():
    assert binom_ust_kuyruk(0, 10, 0.3) == 1.0
    assert binom_ust_kuyruk(11, 10, 0.3) == 0.0
    kesin = sum(math.comb(10, i) * 0.3**i * 0.7 ** (10 - i) for i in range(6, 11))
    assert binom_ust_kuyruk(6, 10, 0.3) == pytest.approx(kesin, rel=1e-9)
    assert 0 < binom_ust_kuyruk(700, 1500, 181 / 546) < 1e-10
    assert bh([0.01, 0.04, 0.03, 0.2]) == pytest.approx([0.04, 0.0533333, 0.0533333, 0.2], rel=1e-4)


def test_arac_sqlleri_guarddan_gecer_ve_salt_okunur(conn):
    from bakim.guard import calistir

    adimlar = [
        *metrik_hesapla(conn, {"metrik": "parca_maliyeti", "kirilim": ["ekipman_tipi"], "filtreler": {"ekipman_tipi": ["Pompa"]}}),
        *artis_testi(conn, {"duzey": "ekipman", "filtreler": {"hat": ["Finiş Hadde"]}}),
        *odak_adaylari(conn, {}),
        *stok_durumu(conn, {"ufuk_gun": 30}),
    ]
    for adim in adimlar:
        assert adim.hata is None and adim.amac
        assert calistir(conn, adim.sql).satirlar == [s[: len(calistir(conn, adim.sql).kolonlar)] for s in adim.satirlar]


def test_artis_testi_alt_duzey_yalniz_anlamli_artista_calisir(conn):
    adimlar = artis_testi(conn, {"filtreler": {"ariza_kodu": ["M01"]}, "duzey": "genel"})
    assert len(adimlar) == 2
    adimlar = artis_testi(conn, {"metrik": "durus", "filtreler": {"ariza_kodu": ["M01"]}, "duzey": "tesis"})
    assert not any("alt düzey" in a.amac for a in adimlar)
