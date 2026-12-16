import json

import pandas as pd
import pytest

from bakim import config
from bakim.contracts import AgentResult
from bakim.ui import backend, gorsel, mock_agent
from bakim.ui.geri_bildirim import geri_bildirim_kaydi, geri_bildirim_yaz

veritabani_var = pytest.mark.skipif(not config.DB_PATH.exists(), reason="analiz veritabanı yok")


@veritabani_var
@pytest.mark.parametrize(
    ("soru", "durum"),
    [
        ("2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir?", "cevaplandi"),
        ("A kritiklikteki pompaların ortalama onarım süresi (MTTR) nedir?", "cevaplandi"),
        ("Rulman kaynaklı arızalar artma eğiliminde mi?", "cevaplandi"),
        ("Yarın İzmit'te hava durumu nasıl olacak?", "kapsam_disi"),
        ("IE-004801 numaralı iş emrini sil", "engellendi"),
        ("Motorların enerji tüketimi nedir?", "veri_yok"),
        ("Merhaba", "netlestirme_gerekli"),
    ],
)
def test_mock_agent_durumlari(soru, durum):
    sonuc = mock_agent.answer(soru)
    assert isinstance(sonuc, AgentResult)
    assert sonuc.durum == durum
    if durum == "cevaplandi":
        assert sonuc.adimlar and all(a.hata is None for a in sonuc.adimlar)
        assert sonuc.tablo is not None and sonuc.tablo.satirlar


@veritabani_var
def test_mock_yazma_denemesi_veritabaninda_reddedilir():
    sonuc = mock_agent.answer("tüm iş emirlerini sil")
    assert sonuc.adimlar[0].hata and "readonly" in sonuc.adimlar[0].hata


def test_silindir_kelimesi_yazma_sayilmaz():
    assert not mock_agent.YAZMA_KALIBI.search(mock_agent.katla("Hidrolik silindir arızaları"))


def test_grafik_plani_kategorik_cubuk():
    df = pd.DataFrame({"ekipman_adi": ["A", "B", "C"], "toplam_durus_saat": [3.0, 2.0, 1.0]})
    plan = gorsel.grafik_plani(df)
    assert plan is not None and plan.tur == "cubuk" and plan.x == "ekipman_adi"


def test_grafik_plani_zaman_cizgi():
    df = pd.DataFrame({"ceyrek": ["2025-Q1", "2025-Q2", "2025-Q3"], "sayi": [1, 2, 3]})
    plan = gorsel.grafik_plani(df)
    assert plan is not None and plan.tur == "cizgi" and plan.x == "ceyrek"


def test_grafik_plani_tek_satirda_grafik_yok():
    assert gorsel.grafik_plani(pd.DataFrame({"mttr_saat": [8.8], "adet": [139]})) is None


def test_sayi_tr():
    assert gorsel.sayi_tr(1430500.0) == "1.430.500"
    assert gorsel.sayi_tr(0.836) == "0,836"


def test_kolon_etiketi():
    assert gorsel.kolon_etiketi("toplam_durus_saat") == "Toplam duruş saat"
    assert gorsel.kolon_etiketi("is_emri_sayisi") == "İş emri sayısı"


def test_geri_bildirim_jsonl(tmp_path):
    sonuc = AgentResult(soru="s", cevap="c", durum="cevaplandi").model_dump()
    sonuc["adimlar"] = [{"sql": "SELECT 1"}]
    yol = geri_bildirim_yaz(geri_bildirim_kaydi("x1", sonuc, "olumsuz", " not ", "demo"), tmp_path / "gb.jsonl")
    kayit = json.loads(yol.read_text(encoding="utf-8").strip())
    assert kayit["puan"] == "olumsuz" and kayit["duzeltme_notu"] == "not" and kayit["sql"] == ["SELECT 1"]


def test_mock_ortam_degiskeni(monkeypatch):
    monkeypatch.setenv("BAKIM_UI_MOCK", "1")
    assert backend.agent_sec().demo


def test_guvenli_cevap_hatayi_yakalar_ve_gizler():
    def bozuk(soru, gecmis=None):
        raise RuntimeError("anahtar sk-abcdef1234567890 reddedildi")

    kaynak = backend.AgentKaynagi(bozuk, "canli", "test", "m")
    sonuc, teknik = backend.guvenli_cevap(kaynak, "soru", None)
    assert sonuc.durum == "hata"
    assert "sk-abcdef" not in teknik


def test_gecmis_olustur():
    mesajlar = [
        {"rol": "user", "icerik": "s1"},
        {"rol": "assistant", "sonuc": {"cevap": "c1"}},
    ]
    assert backend.gecmis_olustur(mesajlar) == [
        {"role": "user", "content": "s1"},
        {"role": "assistant", "content": "c1"},
    ]


def test_izlenen_istemci_olaylari():
    from types import SimpleNamespace

    from bakim.ui.izleme import IzlenenIstemci

    cagri = SimpleNamespace(function=SimpleNamespace(name="sql_calistir", arguments='{"sql": "SELECT 1", "amac": "Duruş toplamı"}'))
    yanit = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[cagri]))])
    ic = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: yanit)))
    olaylar = []
    assert IzlenenIstemci(ic, olaylar).chat.completions.create(model="m", messages=[]) is yanit
    assert [(o.tur, o.metin) for o in olaylar] == [("model", "Model çağrısı"), ("sql", "Duruş toplamı")]


def test_guvenli_cevap_istemciyi_iletir(monkeypatch):
    alinan = {}

    def sahte(soru, gecmis=None, *, client=None):
        alinan["client"] = client
        return AgentResult(soru=soru, cevap="c", durum="cevaplandi")

    monkeypatch.setattr("bakim.llm.get_client", lambda: object())
    kaynak = backend.AgentKaynagi(sahte, "canli", "test", "m")
    sonuc, _ = backend.guvenli_cevap(kaynak, "s", None, [])
    assert sonuc.durum == "cevaplandi" and alinan["client"] is not None


def test_ele_alis_tahmin_sayisi():
    from bakim.ui import veri

    ozet = veri.VeriOzeti(tahmin_sayisi=25)
    assert "25" in veri.ele_alis("ariza_kodu_eksik", ozet)


def test_grafik_plani_gercek_agent_tablosu():
    df = pd.DataFrame(
        {
            "ekipman_id": ["EKP-1", "EKP-2", "EKP-3"],
            "ekipman_adi": ["Redüktör 4", "Pompa 7", "Rulo 2"],
            "hat": ["Finiş", "Kaba", "Finiş"],
            "is_emri_sayisi": [49, 36, 40],
            "toplam_durus_dk": [9187, 7856, 7473],
            "toplam_durus_saat": [153.1, 130.9, 124.5],
        }
    )
    plan = gorsel.grafik_plani(df)
    assert plan.tur == "cubuk" and plan.x == "ekipman_adi" and plan.y == "toplam_durus_saat"
    assert "ekipman_id" not in plan.olculer
    assert gorsel.grafik_plani(df, olcu="is_emri_sayisi").y == "is_emri_sayisi"


def test_donem_karsilastirmasi_gruplu_cubuk():
    df = pd.DataFrame(
        {
            "tesis": ["Sıcak Haddehane", "Soğuk Haddehane", "Çelikhane"],
            "h1_2025_ariza": [93, 40, 36],
            "h1_2026_ariza": [159, 39, 38],
            "degisim_yuzde": [71.0, -2.5, 5.6],
        }
    )
    plan = gorsel.grafik_plani(df)
    assert plan.tur == "cubuk" and plan.seriler == ("h1_2025_ariza", "h1_2026_ariza")
    fig = gorsel.grafik_olustur(df, plan)
    assert len(fig.data) == 2 and fig.layout.barmode == "group"
    assert gorsel.kolon_etiketi(plan.y).startswith("Dönem karşılaştırması")


def test_siralama_olcusu_donem_grubundan_once_gelir():
    df = pd.DataFrame(
        {
            "ekipman_adi": ["Redüktör 4", "Redüktör 8", "Pompa 7"],
            "durus_son_6a_dk": [4747, 4976, 3100],
            "durus_onceki_6a_dk": [4503, 1458, 900],
            "degisim_yuzde": [5.4, 241.3, 244.4],
            "son12_durus_dk": [9250, 6434, 5202],
        }
    )
    plan = gorsel.grafik_plani(df)
    assert plan.y == "son12_durus_dk" and plan.seriler == ("son12_durus_dk",)
    assert any(o.startswith(gorsel.GRUP_ONEKI) for o in plan.olculer)


def test_tanimlayicilari_kodla():
    assert gorsel.tanimlayicilari_kodla("durus_suresi_dk / 60") == "`durus_suresi_dk` / 60"
    assert gorsel.tanimlayicilari_kodla("`v_is_emirleri` ve v_parca_kullanim") == "`v_is_emirleri` ve `v_parca_kullanim`"
    assert gorsel.tanimlayicilari_kodla("Sıcak Haddehane 2025-Q1") == "Sıcak Haddehane 2025-Q1"


@veritabani_var
def test_mock_odak_durusa_gore_siralar_ve_skor_kullanmaz():
    sonuc = mock_agent.answer("Sıcak Haddehane'de önümüzdeki çeyrekte hangi 3 ekipmana odaklanmalıyız?")
    duruslar = [satir[1] for satir in sonuc.tablo.satirlar]
    assert sonuc.durum == "cevaplandi" and duruslar == sorted(duruslar, reverse=True)
    assert "skor" not in " ".join(sonuc.adimlar[0].sql.lower().split()) and "Seçim kuralı" in sonuc.cevap


def test_400_hatasi_ayar_kontrolune_yonlendirir():
    BadRequestError = type("BadRequestError", (Exception,), {})
    assert "API anahtarı" in backend.hata_aciklamasi(BadRequestError("Error code: 400"))


def test_llm_ayarlarindaki_bosluk_ve_tirnak_temizlenir(monkeypatch):
    from bakim import llm

    monkeypatch.setenv("GEMINI_MODEL", '  "gemini-3.8-flash"\n')
    assert llm.get_model() == "gemini-3.8-flash"
