import json

import pytest
from openai.types.chat import ChatCompletion

from bakim import config
from bakim.agent import answer
from bakim.agent.dayanak import cevaptaki_sayilar, dayanaksiz_sayilar, kaynak_sayilari
from bakim.agent.semantik import sistem_promptu

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="Önce scripts/build_db.py çalıştırılmalı")


def arac_cagrisi(ad: str, **argumanlar) -> dict:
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
                cevap="En çok ekipman Sıcak Haddehane'de: 40 ekipman.",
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
    assert {a["function"]["name"] for a in ilk_istek["tools"]} == {"sql_calistir", "ornek_degerler", "sonuc_ver"}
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
                arac_cagrisi("ornek_degerler", nesne="v_is_emirleri", kolon="durum"),
            ],
            arac_cagrisi("sonuc_ver", cevap="4 tesis var.", durum="cevaplandi", varsayimlar=[]),
        ]
    )
    assert sonuc.durum == "cevaplandi"
    assert len(sonuc.adimlar) == 2
    assert sonuc.adimlar[1].kolonlar == ["deger", "kayit_sayisi"]
    assert len(llm.tool_mesajlari(1)) == 2


def test_ornek_degerler_gecersiz_kolon_adi():
    sonuc, _ = calistir(
        [
            arac_cagrisi("ornek_degerler", nesne="v_ekipman", kolon="tesis; DROP TABLE meta"),
            arac_cagrisi("ornek_degerler", nesne="is_emirleri", kolon="durum"),
            arac_cagrisi("sonuc_ver", cevap="Yapılamadı.", durum="veri_yok", varsayimlar=[]),
        ]
    )
    assert all(a.hata for a in sonuc.adimlar)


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
    assert "bağlantı yok" in sonuc.cevap


def test_bos_soru():
    sonuc = answer("  ", client=SahteLLM([]), model="sahte")
    assert sonuc.durum == "netlestirme_gerekli"


def test_sistem_promptu_semantik_katman_icerir():
    prompt = sistem_promptu()
    for beklenen in ["v_is_emirleri", "cozum_dk", "2026-06-30", "M01", "Sıcak Haddehane", "Finiş Hadde", "MTTR", "Odak skoru"]:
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
