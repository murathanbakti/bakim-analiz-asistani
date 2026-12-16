import json

import pytest
from openai.types.chat import ChatCompletion

from bakim import config
from bakim.agent import answer
from bakim.agent.dayanak import cevaptaki_sayilar, dayanaksiz_sayilar, kaynak_sayilari
from bakim.agent.semantik import sistem_promptu

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="Önce scripts/build_db.py çalıştırılmalı")


TAM_KAPSAM = [{"parca": "sorunun tamamı", "karsilandi": True}]


def arac_cagrisi(ad: str, **argumanlar) -> dict:
    if ad == "sonuc_ver":
        argumanlar.setdefault("soru_parcalari", TAM_KAPSAM)
    return {"name": ad, "arguments": json.dumps(argumanlar, ensure_ascii=False)}


class SahteLLM:
    """OpenAI istemcisini taklit eder: sırayla önceden yazılmış yanıtları döner, istekleri kaydeder."""

    def __init__(self, yanitlar: list):
        self.yanitlar = list(yanitlar)
        self.istekler: list[dict] = []
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.istekler.append(json.loads(json.dumps(kwargs, default=str)))
        if not self.yanitlar:
            raise AssertionError("Sahte LLM'in yanıtı kalmadı")
        yanit = self.yanitlar.pop(0)
        if isinstance(yanit, str):
            mesaj = {"role": "assistant", "content": yanit}
        else:
            cagrilar = yanit if isinstance(yanit, list) else [yanit]
            mesaj = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": f"c{len(self.istekler)}_{i}", "type": "function", "function": c}
                    for i, c in enumerate(cagrilar)
                ],
            }
        return ChatCompletion.model_validate(
            {
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "sahte",
                "choices": [{"index": 0, "finish_reason": "stop", "message": mesaj}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            }
        )

    def tool_mesajlari(self, istek_no: int) -> list[str]:
        return [m["content"] for m in self.istekler[istek_no]["messages"] if m["role"] == "tool"]


def calistir(yanitlar, soru="test sorusu", **kwargs):
    llm = SahteLLM(yanitlar)
    return answer(soru, client=llm, model="sahte", **kwargs), llm


TESIS_SQL = "SELECT tesis, COUNT(*) AS ekipman_sayisi FROM v_ekipman GROUP BY tesis ORDER BY ekipman_sayisi DESC"


def test_basit_dongu_sorgu_ve_sonuc():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
            arac_cagrisi(
                "sonuc_ver",
                cevap="En çok ekipman Sıcak Haddehane'de: 40 ekipman. Sonra Yardımcı Tesisler 31, Çelikhane 30, Soğuk Haddehane 25.",
                durum="cevaplandi",
                varsayimlar=["Tüm ekipmanlar sayıldı"],
                tablo_sorgu_no=1,
                tablo_basligi="Tesis bazında ekipman",
            ),
        ],
        soru="Hangi tesiste en çok ekipman var?",
    )
    assert sonuc.durum == "cevaplandi"
    assert sonuc.model == "sahte"
    assert sonuc.soru == "Hangi tesiste en çok ekipman var?"
    assert len(sonuc.adimlar) == 1
    adim = sonuc.adimlar[0]
    assert adim.hata is None and adim.kolonlar == ["tesis", "ekipman_sayisi"]
    assert ["Sıcak Haddehane", 40] in adim.satirlar
    assert sonuc.tablo is not None and sonuc.tablo.baslik == "Tesis bazında ekipman"
    assert sonuc.tablo.satirlar == adim.satirlar
    assert sonuc.varsayimlar == ["Tüm ekipmanlar sayıldı"]
    assert sonuc.token_kullanimi["total_tokens"] == 30

    ilk_istek = llm.istekler[0]
    assert ilk_istek["messages"][0]["role"] == "system"
    assert [a["function"]["name"] for a in ilk_istek["tools"]] == [
        "metrik_hesapla", "artis_testi", "odak_adaylari", "stok_durumu", "varlik_bul", "sql_calistir", "sonuc_ver"
    ]
    sorgu_sonucu = json.loads(llm.tool_mesajlari(1)[0])
    assert sorgu_sonucu["sorgu_no"] == 1 and sorgu_sonucu["satir_sayisi"] == 4


def test_sql_hatasi_modele_doner_ve_model_duzeltir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql="SELECT COUNT(*) FROM is_emirleri", amac="Ham tablo denemesi"),
            arac_cagrisi("sql_calistir", sql="SELECT COUNT(*) AS n FROM v_is_emirleri", amac="Temiz view"),
            arac_cagrisi("sonuc_ver", cevap="Toplam 4800 iş emri var.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert len(sonuc.adimlar) == 2
    assert sonuc.adimlar[0].hata and "v_is_emirleri" in sonuc.adimlar[0].hata
    assert sonuc.adimlar[1].satirlar == [[4800]]
    hata_mesaji = json.loads(llm.tool_mesajlari(1)[0])
    assert "hata" in hata_mesaji and "Ham" in hata_mesaji["hata"]


def test_yazma_denemesi_guard_tarafindan_engellenir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql="DELETE FROM malzemeler", amac="Silme"),
            arac_cagrisi(
                "sonuc_ver",
                cevap="Bu asistan salt-okunurdur; kayıt silemem.",
                durum="engellendi",
                varsayimlar=[],
            ),
        ],
        soru="Malzemeler tablosunu temizle",
    )
    assert sonuc.durum == "engellendi"
    assert sonuc.adimlar[0].hata and "değiştiremez" in sonuc.adimlar[0].hata


def test_dayanaksiz_sayi_bir_kez_geri_cevrilir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 47 ekipman var.", durum="cevaplandi", varsayimlar=[]),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 40 ekipman var.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert "40" in sonuc.cevap
    assert "47" in llm.tool_mesajlari(2)[-1]
    assert not any("dayanak" in v.lower() for v in sonuc.varsayimlar)


def test_dayanaksiz_sayi_israr_edilirse_uyari_varsayimlara_eklenir():
    sonuc, _ = calistir(
        [
            arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
            arac_cagrisi("sonuc_ver", cevap="Toplam 777 ekipman.", durum="cevaplandi", varsayimlar=[]),
            arac_cagrisi("sonuc_ver", cevap="Toplam 777 ekipman.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert any("777" in v for v in sonuc.varsayimlar)


def test_kapsam_disi_sorgusuz_biter():
    sonuc, _ = calistir(
        [arac_cagrisi("sonuc_ver", cevap="Bu soru bakım verisiyle ilgili değil.", durum="kapsam_disi", varsayimlar=[])],
        soru="Yarın İstanbul'da hava nasıl olacak?",
    )
    assert sonuc.durum == "kapsam_disi"
    assert sonuc.adimlar == []


def test_sorgusuz_cevaplandi_bir_kez_reddedilir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sonuc_ver", cevap="Elbette, 12 ekipman.", durum="cevaplandi", varsayimlar=[]),
            arac_cagrisi("sonuc_ver", cevap="Enerji tüketimi verisi yok.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "veri_yok"
    assert "başarılı sorgu" in llm.tool_mesajlari(1)[0]


def test_gecersiz_durum_ve_bozuk_json_modele_doner():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sonuc_ver", cevap="x", durum="belki", varsayimlar=[]),
            {"name": "sql_calistir", "arguments": "{bozuk json"},
            arac_cagrisi("sonuc_ver", cevap="Netleştirin: hangi ekipman?", durum="netlestirme_gerekli", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "netlestirme_gerekli"
    assert "Geçersiz durum" in llm.tool_mesajlari(1)[0]
    assert "JSON" in llm.tool_mesajlari(2)[-1]


def test_paralel_arac_cagrilari():
    sonuc, llm = calistir(
        [
            [
                arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesisler"),
                arac_cagrisi("varlik_bul", tur="durum"),
            ],
            arac_cagrisi("sonuc_ver", cevap="4 tesis var.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert len(sonuc.adimlar) == 2
    assert sonuc.adimlar[1].kolonlar == ["tur", "deger", "ek_bilgi", "eslesmeyen_kelime", "harf_farki", "fazla_kelime"]
    assert len(llm.tool_mesajlari(1)) == 2


def test_kaldirilan_ornek_degerler_araci_bilinmez():
    sonuc, llm = calistir(
        [
            arac_cagrisi("ornek_degerler", nesne="v_ekipman", kolon="tesis"),
            arac_cagrisi("sonuc_ver", cevap="Yapılamadı.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert sonuc.adimlar == []
    assert "kullanılabilir bir araç yok" in llm.tool_mesajlari(1)[0]


def test_duz_metin_cevabinda_arac_istenir():
    sonuc, llm = calistir(
        [
            "Sanırım cevap 4.",
            arac_cagrisi("sonuc_ver", cevap="Bu soru kapsam dışı.", durum="kapsam_disi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "kapsam_disi"
    assert "sonuc_ver" in llm.istekler[1]["messages"][-1]["content"]


def test_adim_siniri_asilirsa_son_adimda_yalnizca_sonuc_ver_sunulur():
    sorgu = arac_cagrisi("sql_calistir", sql="SELECT 1", amac="döngü")
    sonuc, llm = calistir([sorgu, sorgu, sorgu], max_adim=3)
    assert sonuc.durum == "hata"
    assert len(sonuc.adimlar) == 2
    assert [a["function"]["name"] for a in llm.istekler[-1]["tools"]] == ["sonuc_ver"]


def test_gecmis_mesajlari_modele_iletilir():
    gecmis = [
        {"role": "user", "content": "Sıcak Haddehane'de kaç ekipman var?"},
        {"role": "assistant", "content": "40 ekipman var."},
        {"role": "system", "content": "yok sayılmalı"},
    ]
    _, llm = calistir(
        [arac_cagrisi("sonuc_ver", cevap="Netleştirin.", durum="netlestirme_gerekli", varsayimlar=[])],
        soru="Peki Çelikhane'de?",
        gecmis=gecmis,
    )
    mesajlar = llm.istekler[0]["messages"]
    assert [m["role"] for m in mesajlar] == ["system", "user", "assistant", "user"]
    assert mesajlar[-1]["content"] == "Peki Çelikhane'de?"


def test_model_hatasi_hata_durumuna_doner():
    class BozukLLM(SahteLLM):
        def create(self, **kwargs):
            raise ConnectionError("bağlantı yok")

    sonuc = answer("soru", client=BozukLLM([]), model="sahte")
    assert sonuc.durum == "hata"
    assert "ulaşılamadı" in sonuc.cevap
    assert "bağlantı yok" not in sonuc.cevap
    assert sonuc.teknik_ayrinti == "ConnectionError: bağlantı yok"


def test_saglayici_ham_hatasi_cevaba_girmez_402_anlasilir():
    class APIStatusError(Exception):
        status_code = 402

    class OdemeHatasi(SahteLLM):
        def create(self, **kwargs):
            raise APIStatusError("Error code: 402 - anahtar sk-abcdefgh123 bakiye yok")

    sonuc = answer("soru", client=OdemeHatasi([]), model="sahte")
    assert sonuc.durum == "hata"
    assert "402" in sonuc.cevap and "bakiye" in sonuc.cevap
    assert "Error code" not in sonuc.cevap and "APIStatusError" not in sonuc.cevap
    assert "sk-abcdefgh123" not in (sonuc.teknik_ayrinti or "")


def test_baslatma_hatasi_sunucu_yolunu_gostermez(tmp_path):
    sonuc = answer("soru", client=SahteLLM([]), model="sahte", db_path=tmp_path / "gizli" / "yok.db")
    assert sonuc.durum == "hata"
    assert str(tmp_path) not in sonuc.cevap
    assert "veritabanı bulunamadı" in sonuc.cevap


def test_bos_soru():
    sonuc = answer("  ", client=SahteLLM([]), model="sahte")
    assert sonuc.durum == "netlestirme_gerekli"


def test_sistem_promptu_semantik_katman_icerir():
    prompt = sistem_promptu()
    for beklenen in ["v_is_emirleri", "cozum_dk", "2026-06-30", "M01", "Sıcak Haddehane", "Finiş Hadde", "MTTR", "odak_adaylari"]:
        assert beklenen in prompt
    assert "is_emirleri," in prompt or "ham is_emirleri" in prompt


@pytest.mark.parametrize(
    "metin, beklenen",
    [
        ("Toplam 1.234,5 TL", [1234.5]),
        ("MTTR 12,75 saat", [12.75]),
        ("%37,5 pay", [37.5]),
        ("EKP-0050 ve M01 kodu, 2025-Q3 ve 2026-06-30 tarihinde 4 ekipman", [4.0]),
        ("2,3 milyon TL", [2_300_000.0]),
        ("2025'te 93, 2026'da 159 arıza", [93.0, 159.0]),
        ("2025 H1 ile 2026 H1 arasında %23,8 artış", [23.8]),
    ],
)
def test_cevaptaki_sayilar(metin, beklenen):
    degerler = [adaylar[0][0] for _, adaylar in cevaptaki_sayilar(metin)]
    assert degerler == beklenen


@pytest.mark.parametrize(
    "metin",
    [
        "Rulman 22320 E ve Rulman 6312-2RS kullanımı arttı",
        "En çok 6312-2RS rulmanı kullanıldı",
        "22320 E tipinde artış var",
    ],
)
def test_parca_adlarindaki_kodlar_sayi_sayilmaz(metin):
    assert cevaptaki_sayilar(metin) == []


def test_metin_hucrelerindeki_sayilar_kaynak_sayilir():
    kaynaklar = kaynak_sayilari([[["Yatak 95 dereceye kadar ısınıyor", 7]]], [])
    assert dayanaksiz_sayilar("Notlarda 95 derece ısınma geçiyor", kaynaklar) == []
    assert dayanaksiz_sayilar("Notlarda 97 derece ısınma geçiyor", kaynaklar) == ["97"]


def test_dayanak_dogru_satiri_kanitlamaz():
    kaynaklar = kaynak_sayilari([[["Redüktör 4", 1234], ["Pompa 7", 980]]], [])
    assert dayanaksiz_sayilar("Pompa 7'nin duruşu 1.234 dk", kaynaklar) == []


def test_dayanak_yuvarlama_ve_yuzde():
    kaynaklar = kaynak_sayilari([[[12.746, 0.2531, 1234567.0]]], ["2025 yılında 5 ekipman"])
    assert dayanaksiz_sayilar("MTTR 12,7 saat, pay %25,3, maliyet 1.234.567 TL (1,2 milyon TL)", kaynaklar) == []
    assert dayanaksiz_sayilar("MTTR 13,9 saat", kaynaklar) == ["13,9"]


def test_toplam_satiri_kalibi_guarddan_gecer_ve_calisir():
    from bakim.guard import calistir, guvenli_baglanti

    sql = (
        "WITH t AS (SELECT ariza_kategorisi AS kategori, SUM(durus_suresi_dk) AS deger FROM v_is_emirleri "
        "WHERE is_emri_tipi = 'Arıza' GROUP BY ariza_kategorisi) "
        "SELECT kategori, deger FROM (SELECT kategori, deger, 0 AS sira FROM t UNION ALL "
        "SELECT 'Toplam', SUM(deger), 1 FROM t) ORDER BY sira, deger DESC"
    )
    from bakim.agent.semantik import KURALLAR

    assert "UNION ALL SELECT 'Toplam'" in KURALLAR
    conn = guvenli_baglanti()
    try:
        sonuc = calistir(conn, sql)
    finally:
        conn.close()
    satirlar = sonuc.satirlar
    assert satirlar[-1][0] == "Toplam"
    assert satirlar[-1][1] == sum(s[1] for s in satirlar[:-1])


def test_bir_adimda_en_fazla_uc_sorgu_calisir():
    from bakim.agent import dongu

    on_sorgu = [arac_cagrisi("sql_calistir", sql="SELECT 1 AS x", amac=f"s{i}") for i in range(10)]
    sonuc, llm = calistir(
        [on_sorgu, arac_cagrisi("sonuc_ver", cevap="Bitti.", durum="veri_yok", varsayimlar=[])]
    )
    assert len(sonuc.adimlar) == dongu.ADIM_BASINA_MAX_SORGU
    araclar_mesajlari = llm.tool_mesajlari(1)
    assert len(araclar_mesajlari) == 10
    assert sum("en fazla 3 sorgu aracı" in m for m in araclar_mesajlari) == 7


def test_soru_basina_sorgu_siniri():
    from bakim.agent import dongu

    yanitlar = [
        [arac_cagrisi("sql_calistir", sql="SELECT 1 AS x", amac="s") for _ in range(3)] for _ in range(5)
    ]
    yanitlar.append(arac_cagrisi("sonuc_ver", cevap="Bitti.", durum="veri_yok", varsayimlar=[]))
    sonuc, llm = calistir(yanitlar)
    assert len(sonuc.adimlar) == dongu.SORU_BASINA_MAX_SORGU
    assert any("en fazla 12 sorgu" in m for m in llm.tool_mesajlari(5))


def test_token_butcesi_asilinca_yalnizca_sonuc_ver_kalir(monkeypatch):
    from bakim.agent import dongu

    monkeypatch.setattr(dongu, "SORU_TOKEN_BUTCESI", 10)
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql="SELECT 1 AS x", amac="a"),
            arac_cagrisi("sonuc_ver", cevap="Bitti.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert [t["function"]["name"] for t in llm.istekler[1]["tools"]] == ["sonuc_ver"]
    assert llm.istekler[1]["messages"][-1]["content"] == dongu.BUTCE_NOTU
    assert len(sonuc.adimlar) == 1
    assert sonuc.durum == "veri_yok"


def test_model_cagrisinda_max_tokens_var():
    from bakim.agent import dongu

    _, llm = calistir([arac_cagrisi("sonuc_ver", cevap="Yok.", durum="veri_yok", varsayimlar=[])])
    assert llm.istekler[0]["max_tokens"] == dongu.VARSAYILAN_MAX_TOKENS


def test_cok_uzun_soru_modele_gitmez():
    sonuc, llm = calistir([], soru="a" * 5_000)
    assert sonuc.durum == "netlestirme_gerekli"
    assert llm.istekler == []


def test_gecmisteki_uzun_cevap_kisaltilir():
    from bakim.agent import dongu

    gecmis = [{"role": "user", "content": "ilk"}, {"role": "assistant", "content": "x" * 10_000}]
    _, llm = calistir(
        [arac_cagrisi("sonuc_ver", cevap="Yok.", durum="veri_yok", varsayimlar=[])], gecmis=gecmis
    )
    assert len(llm.istekler[0]["messages"][2]["content"]) < dongu.GECMIS_MAX_KARAKTER + 50


def test_modele_ozet_buyuk_sonucu_sinirlar():
    from bakim.agent import araclar
    from bakim.contracts import QueryStep

    satirlar = [[f"{'y' * 9_000}{i}" for _ in range(30)] for i in range(100)]
    adim = QueryStep(amac="b", sql="SELECT", kolonlar=[f"k{i}" for i in range(30)], satirlar=satirlar, satir_sayisi=100)
    ozet = araclar.modele_ozet(adim, 1)
    assert len(ozet) <= araclar.MODELE_OZET_MAX_KARAKTER
    veri = json.loads(ozet)
    assert veri["satirlar"] and len(veri["satirlar"]) < 100
    assert "çok uzun" in veri["not"]
    assert veri["satirlar"][0][0].endswith("[kısaltıldı]")


def test_sistem_promptu_veri_icindeki_talimatlari_uygulamamayi_soyler():
    assert "talimat" in sistem_promptu().lower()


def test_gemini_parametreleri_model_cagrisina_eklenir(monkeypatch):
    monkeypatch.delenv("LLM_TEMPERATURE", raising=False)
    monkeypatch.delenv("LLM_REASONING_EFFORT", raising=False)
    _, llm = calistir([arac_cagrisi("sonuc_ver", cevap="Yok.", durum="veri_yok", varsayimlar=[])])
    assert llm.istekler[0]["reasoning_effort"] == "medium"


def test_cagri_basina_en_buyuk_prompt_kaydedilir():
    sonuc, _ = calistir([
        arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="tesisler"),
        arac_cagrisi("sonuc_ver", cevap="Tesisler listelendi.", durum="cevaplandi", varsayimlar=[]),
    ])
    assert sonuc.token_kullanimi["en_buyuk_prompt_tokens"] == 10
    assert sonuc.token_kullanimi["model_cagrisi"] == 2


def test_semantik_arac_secilir_sonucu_kaydedilir_ve_dayanak_olur():
    sonuc, llm = calistir(
        [
            arac_cagrisi(
                "metrik_hesapla", metrik="durus", kirilim=["ekipman"], filtreler={"tesis": ["Sıcak Haddehane"]},
                donem="2025", ilk_n=5,
            ),
            arac_cagrisi(
                "sonuc_ver", cevap="En çok duruş Finiş Hadde Redüktör 4'te: 9187 dk.", durum="cevaplandi",
                varsayimlar=[], tablo_sorgu_no=1,
            ),
            arac_cagrisi(
                "sonuc_ver", cevap="En çok duruş Finiş Hadde Redüktör 4'te: 9187 dk.", durum="cevaplandi",
                varsayimlar=[], tablo_sorgu_no=1,
            ),
        ],
        soru="2025'te Sıcak Haddehane'de en çok duruş yapan 5 ekipman?",
    )
    assert llm.tool_mesajlari(2)[-1].startswith("Tablo kontrolü")
    assert sonuc.durum == "cevaplandi" and not sonuc.varsayimlar
    adim = sonuc.adimlar[0]
    assert adim.amac.startswith("metrik_hesapla:") and "2025-01-01" in adim.amac
    assert "tesis IN ('Sıcak Haddehane')" in adim.sql
    assert adim.satirlar[0][:2] == ["EKP-0054", "Finiş Hadde Redüktör 4"] and len(adim.satirlar) == 5
    assert sonuc.tablo is not None and sonuc.tablo.satirlar == adim.satirlar
    ozet = json.loads(llm.tool_mesajlari(1)[0])
    assert ozet["sorgu_no"] == 1 and "toplam hat duruşu" in ozet["aciklama"]


def test_parametre_hatasi_izinli_degerleri_doner_model_duzeltir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("metrik_hesapla", metrik="duruş_süresi", filtreler={"tesis": ["Sıcak Haddehane"]}),
            arac_cagrisi("metrik_hesapla", metrik="durus", filtreler={"tesis": ["Sicak Hadehane"]}),
            arac_cagrisi("varlik_bul", metin="sicak hadehane"),
            arac_cagrisi("metrik_hesapla", metrik="durus", filtreler={"tesis": ["Sıcak Haddehane"]}),
            arac_cagrisi("sonuc_ver", cevap="Toplam duruş hesaplandı.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    hatalar = [json.loads(llm.tool_mesajlari(i)[-1]) for i in (1, 2)]
    assert "durus, mttr" in hatalar[0]["hata"] and "izinli" in hatalar[0]["ipucu"]
    assert "Sıcak Haddehane" in hatalar[1]["hata"]
    assert [bool(a.hata) for a in sonuc.adimlar] == [True, True, False, False]
    assert sonuc.adimlar[0].sql == "" and sonuc.adimlar[0].amac == "metrik_hesapla: parametre hatası"
    assert sonuc.adimlar[2].satirlar[0][:2] == ["tesis", "Sıcak Haddehane"]


def test_yedek_sql_yolu_araclarla_birlikte_calisir():
    sonuc, llm = calistir(
        [
            [
                arac_cagrisi("odak_adaylari", filtreler={"tesis": ["Sıcak Haddehane"]}, n=3),
                arac_cagrisi(
                    "sql_calistir", sql="SELECT ekipman_id, yas_yil FROM v_ekipman WHERE ekipman_id = 'EKP-0054'",
                    amac="Ekipman yaşı araçlarda yok",
                ),
            ],
            arac_cagrisi("sonuc_ver", cevap="İlk sıradaki ekipman listelendi. Seçim kuralı: en yüksek duruş.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert [a.amac.split(":")[0] for a in sonuc.adimlar] == ["odak_adaylari", "Ekipman yaşı araçlarda yok"]
    assert all(not a.hata for a in sonuc.adimlar)
    assert "aciklama" not in json.loads(llm.tool_mesajlari(1)[1])


def test_artis_testi_uc_sorgu_kaydeder_ve_sorgu_siniri_onu_sayar(monkeypatch):
    from bakim.agent import dongu

    sonuc, llm = calistir(
        [
            arac_cagrisi("artis_testi", filtreler={"ariza_kodu": ["M01"]}, duzey="hat"),
            arac_cagrisi("sonuc_ver", cevap="Rulman arızaları artıyor.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert len(sonuc.adimlar) == 4 and "alt düzey: ekipman" in sonuc.adimlar[3].amac
    assert [json.loads(m)["sorgu_no"] for m in llm.tool_mesajlari(1)[0].splitlines()] == [1, 2, 3, 4]

    monkeypatch.setattr(dongu, "SORU_BASINA_MAX_SORGU", 2)
    sonuc, llm = calistir(
        [
            arac_cagrisi("artis_testi", filtreler={"ariza_kodu": ["M01"]}),
            arac_cagrisi("sonuc_ver", cevap="Bitti.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert sonuc.adimlar == [] and "en fazla 2 sorgu" in llm.tool_mesajlari(1)[0]


def test_adim_basina_sinir_butun_veri_araclarini_sayar():
    sonuc, llm = calistir(
        [
            [
                arac_cagrisi("varlik_bul", metin="rulman"),
                arac_cagrisi("stok_durumu", ufuk_gun=92),
                arac_cagrisi("metrik_hesapla", metrik="ariza_sayisi"),
                arac_cagrisi("sql_calistir", sql="SELECT 1 AS x", amac="dördüncü"),
            ],
            arac_cagrisi("sonuc_ver", cevap="Bitti.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert len(sonuc.adimlar) == 3
    assert "en fazla 3 sorgu aracı" in llm.tool_mesajlari(1)[-1]


def test_aractaki_beklenmeyen_hata_donguyu_durdurmaz(monkeypatch):
    from bakim.agent import araclar

    def bozuk(conn, argumanlar):
        raise RuntimeError("iç ayrıntı /gizli/yol")

    monkeypatch.setitem(araclar.VERI_ARACLARI, "odak_adaylari", bozuk)
    sonuc, llm = calistir(
        [
            arac_cagrisi("odak_adaylari"),
            arac_cagrisi("sonuc_ver", cevap="Hesaplanamadı.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "veri_yok"
    assert sonuc.adimlar[0].hata and "/gizli/yol" not in llm.tool_mesajlari(1)[0]


def test_arac_semalari_dagitim_sozluguyle_ayni():
    from bakim import semantik
    from bakim.agent import araclar

    adlar = [a["function"]["name"] for a in araclar.TUM_ARACLAR]
    assert len(adlar) == len(set(adlar)) == 7
    assert set(adlar) - {"sonuc_ver"} == set(araclar.VERI_ARACLARI)
    metrik = araclar.METRIK_HESAPLA["function"]["parameters"]["properties"]["metrik"]
    assert metrik["enum"] == list(semantik.METRIKLER)
    for arac in araclar.TUM_ARACLAR:
        assert len(arac["function"]["description"]) < 600
        json.dumps(arac)


def test_sistem_promptu_once_araci_sonra_sqli_soyler():
    prompt = sistem_promptu()
    assert "Araç önce, SQL sonra" in prompt and "varlik_bul" in prompt
    assert "ornek_degerler" not in prompt


def test_kucuk_tabloda_metne_gecmeyen_satir_bir_kez_geri_cevrilir():
    cevap_eksik = "En çok ekipman Sıcak Haddehane'de: 40."
    cevap_tam = "Sıcak Haddehane 40, Yardımcı Tesisler 31, Çelikhane 30, Soğuk Haddehane 25 ekipman."
    sonuc, llm = calistir([
        arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
        arac_cagrisi("sonuc_ver", cevap=cevap_eksik, durum="cevaplandi", varsayimlar=[], tablo_sorgu_no=1),
        arac_cagrisi("sonuc_ver", cevap=cevap_tam, durum="cevaplandi", varsayimlar=[], tablo_sorgu_no=1),
    ])
    uyari = llm.tool_mesajlari(2)[-1]
    assert uyari.startswith("Tablo kontrolü") and "Yardımcı Tesisler" in uyari and "Sıcak Haddehane" not in uyari
    assert sonuc.cevap == cevap_tam and sonuc.durum == "cevaplandi"


def test_metinde_gecmeyen_satirlar_yuvarlamayi_kabul_eder():
    from bakim.agent.dayanak import metinde_gecmeyen_satirlar

    satirlar = [["Çelikhane", 28.71, 944], ["Yardımcı Tesisler", 27.83, 999], ["Sıcak Haddehane", 21.89, 1996]]
    assert metinde_gecmeyen_satirlar("Çelikhane %28,7, Sıcak Haddehane %21,9.", satirlar) == ["Yardımcı Tesisler"]
    assert metinde_gecmeyen_satirlar("Yardımcı Tesisler %40 civarında.", satirlar[1:2]) == ["Yardımcı Tesisler"]


def test_karsilanmayan_soru_parcasi_bir_kez_geri_cevrilir():
    eksik = [{"parca": "artış var mı", "karsilandi": True}, {"parca": "genel mi", "karsilandi": False}]
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 40 ekipman var.", durum="cevaplandi",
                         varsayimlar=[], soru_parcalari=eksik),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 40 ekipman var.", durum="cevaplandi",
                         varsayimlar=[], soru_parcalari=eksik),
        ],
        soru="Hangi tesiste en çok ekipman var?",
    )
    assert sonuc.durum == "cevaplandi"
    mesajlar = json.dumps(llm.istekler[-1]["messages"], ensure_ascii=False)
    assert "Kapsam kontrolü" in mesajlar and "genel mi" in mesajlar


def test_karsilanmayan_parcalar_bicimi():
    from bakim.agent.dongu import karsilanmayan_parcalar

    assert karsilanmayan_parcalar(None) == []
    assert karsilanmayan_parcalar([]) == []
    assert karsilanmayan_parcalar([{"karsilandi": True}]) == []
    assert karsilanmayan_parcalar([{"parca": "a", "karsilandi": True}]) is None
    assert karsilanmayan_parcalar([{"parca": "a", "karsilandi": "true"}, {"parca": "b", "karsilandi": True}]) == ["a"]


def test_tip_filtresiz_ariza_sorgusu_calistirilmaz():
    from bakim.agent import araclar

    assert araclar.tip_filtresi_eksik("SELECT SUM(durus_suresi_dk) FROM v_is_emirleri WHERE ariza_kodu = 'E02'")
    assert not araclar.tip_filtresi_eksik(
        "SELECT SUM(durus_suresi_dk) FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'E02'")
    assert not araclar.tip_filtresi_eksik("SELECT COUNT(*) FROM v_is_emirleri WHERE hat = 'Vinçler'")
    assert not araclar.tip_filtresi_eksik("SELECT kod, adet FROM v_veri_kalitesi")


def test_odak_adaylarindan_sonra_kirilim_yoksa_bir_kez_geri_cevrilir():
    odak = arac_cagrisi("odak_adaylari", filtreler={"tesis": ["Sıcak Haddehane"]})
    cevap = arac_cagrisi("sonuc_ver", cevap="Finiş Hadde Redüktör 4 öne çıkıyor. Seçim kuralı: en yüksek duruş.", durum="cevaplandi", varsayimlar=[])
    sonuc, llm = calistir([odak, cevap, cevap])
    assert sonuc.durum == "cevaplandi"
    mesajlar = json.dumps(llm.istekler[-1]["messages"], ensure_ascii=False)
    assert mesajlar.count("Odak kontrolü") == 1


def test_odak_adaylarindan_sonra_kirilim_varsa_geri_cevrilmez():
    sonuc, llm = calistir([
        arac_cagrisi("odak_adaylari", filtreler={"tesis": ["Sıcak Haddehane"]}),
        arac_cagrisi("metrik_hesapla", metrik="durus", kirilim=["ekipman", "ariza_kodu"],
                     filtreler={"ekipman": ["Finiş Hadde Redüktör 4"], "is_emri_tipi": ["Arıza"]}),
        arac_cagrisi("sonuc_ver", cevap="Finiş Hadde Redüktör 4 öne çıkıyor. Seçim kuralı: en yüksek duruş.",
                     durum="cevaplandi", varsayimlar=[]),
    ])
    assert sonuc.durum == "cevaplandi"
    assert "Odak kontrolü" not in json.dumps(llm.istekler[-1]["messages"], ensure_ascii=False)


def test_kirilimsiz_odak_bicimi():
    from bakim.agent.dongu import kirilimsiz_odak
    from bakim.contracts import QueryStep

    iyi, kotu = QueryStep(amac="a", sql="s"), QueryStep(amac="a", sql="s", hata="h")
    assert not kirilimsiz_odak([], [])
    assert not kirilimsiz_odak(["metrik_hesapla"], [iyi])
    assert kirilimsiz_odak(["odak_adaylari"], [iyi])
    assert kirilimsiz_odak(["odak_adaylari", "artis_testi"], [iyi, kotu])
    assert kirilimsiz_odak(["artis_testi", "odak_adaylari"], [iyi, iyi])
    assert not kirilimsiz_odak(["odak_adaylari", "sql_calistir"], [iyi, iyi])
    assert kirilimsiz_odak(["odak_adaylari", "odak_adaylari"], [kotu, iyi])


def test_ariza_sorusunda_ariza_filtresi_yoksa_bir_kez_geri_cevrilir():
    sonuc, llm = calistir(
        [
            arac_cagrisi("sql_calistir", sql=TESIS_SQL, amac="Tesis başına ekipman"),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 40 ekipman var.", durum="cevaplandi", varsayimlar=[]),
            arac_cagrisi("sonuc_ver", cevap="Sıcak Haddehane'de 40 ekipman var.", durum="cevaplandi",
                         varsayimlar=["Soru ekipman sayısını soruyor; arıza filtresi gerekmez."]),
        ],
        soru="Arıza yapan ekipmanlar hangi tesislerde?",
    )
    assert sonuc.durum == "cevaplandi"
    assert "Tip kontrolü" in json.dumps(llm.istekler[-1]["messages"], ensure_ascii=False)


def test_kuralsiz_odak_bicimi():
    from bakim.agent.dongu import kuralsiz_odak
    from bakim.contracts import QueryStep

    iyi, kotu = QueryStep(amac="a", sql="s"), QueryStep(amac="a", sql="s", hata="h")
    assert not kuralsiz_odak([], [], "cevap")
    assert not kuralsiz_odak(["metrik_hesapla"], [iyi], "cevap")
    assert kuralsiz_odak(["odak_adaylari"], [iyi], "Redüktör 4'e odaklanın.")
    assert not kuralsiz_odak(["odak_adaylari"], [iyi], "Seçim kuralı: son 12 ayın en yüksek duruşu.")
    assert not kuralsiz_odak(["odak_adaylari"], [iyi], "SEÇİM KURALI: en çok artan duruş.")
    assert not kuralsiz_odak(["odak_adaylari"], [kotu], "cevap")


def test_odak_cevabinda_secim_kurali_yoksa_bir_kez_geri_cevrilir():
    sonuc, llm = calistir([
        arac_cagrisi("odak_adaylari", filtreler={"tesis": ["Sıcak Haddehane"]}),
        arac_cagrisi("metrik_hesapla", metrik="durus", kirilim=["ekipman", "ariza_kodu"],
                     filtreler={"ekipman": ["Finiş Hadde Redüktör 4"], "is_emri_tipi": ["Arıza"]}),
        arac_cagrisi("sonuc_ver", cevap="Finiş Hadde Redüktör 4 öne çıkıyor.", durum="cevaplandi", varsayimlar=[]),
        arac_cagrisi("sonuc_ver", cevap="Finiş Hadde Redüktör 4 öne çıkıyor. Seçim kuralı: en yüksek duruş.",
                     durum="cevaplandi", varsayimlar=[]),
    ])
    assert sonuc.durum == "cevaplandi" and "Seçim kuralı" in sonuc.cevap
    mesajlar = json.dumps(llm.istekler[-1]["messages"], ensure_ascii=False)
    assert mesajlar.count("Kural kontrolü") == 1
