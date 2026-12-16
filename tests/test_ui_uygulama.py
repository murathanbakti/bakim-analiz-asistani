from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from bakim import config
from bakim.contracts import AgentResult
from bakim.ui import demo_koruma, gorsel
from bakim.ui.backend import AgentKaynagi

UYGULAMA = str(Path(__file__).resolve().parents[1] / "src" / "bakim" / "ui" / "app.py")

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="analiz veritabanı yok")


@pytest.fixture
def ortam(monkeypatch, tmp_path):
    monkeypatch.setattr(demo_koruma, "KOTA_DOSYASI", tmp_path / "kota.json")
    monkeypatch.setattr(demo_koruma, "SIFRE_AZAMI_BEKLEME_SN", 0)
    monkeypatch.setattr(demo_koruma, "_basarisiz_denemeler", demo_koruma.deque())
    monkeypatch.setenv("DEMO_GUNLUK_LIMIT", "0")
    monkeypatch.setenv("DEMO_OTURUM_LIMIT", "0")
    monkeypatch.delenv("DEMO_SIFRE", raising=False)
    return monkeypatch


def _uygulama(cevap: str = "cevap", cagrilar: list | None = None) -> AppTest:
    cagrilar = [] if cagrilar is None else cagrilar

    def sahte(soru, gecmis=None):
        cagrilar.append(soru)
        return AgentResult(soru=soru, cevap=cevap, durum="cevaplandi", varsayimlar=["![v](https://e.invalid/v.png)"])

    at = AppTest.from_file(UYGULAMA, default_timeout=60)
    at.session_state["kaynak"] = AgentKaynagi(sahte, "canli", "test", "sahte-model")
    return at


def test_bes_hatali_denemeden_sonra_dogru_sifre_de_kabul_edilmez(ortam):
    ortam.setenv("DEMO_SIFRE", "dogru-sifre")
    at = _uygulama()
    at.run()
    for _ in range(demo_koruma.SIFRE_OTURUM_DENEME):
        at.text_input[0].input("yanlis")
        at.button[0].click().run()
    at.run()
    assert not at.text_input
    assert "Çok fazla hatalı deneme" in at.error[0].value
    assert "demo_giris" not in at.session_state


def test_dogru_sifreyle_giris(ortam):
    ortam.setenv("DEMO_SIFRE", "dogru-sifre")
    at = _uygulama()
    at.run()
    at.text_input[0].input("dogru-sifre")
    at.button[0].click().run()
    assert at.session_state["demo_giris"]


def test_sohbeti_temizlemek_oturum_sinirini_sifirlamaz(ortam):
    ortam.setenv("DEMO_OTURUM_LIMIT", "1")
    cagrilar: list = []
    at = _uygulama(cagrilar=cagrilar)
    at.run()
    at.chat_input[0].set_value("soru 1").run()
    at.chat_input[0].set_value("soru 2").run()
    assert len(cagrilar) == 1
    next(b for b in at.button if b.label == "Sohbeti temizle").click().run()
    at.chat_input[0].set_value("soru 3").run()
    assert len(cagrilar) == 1
    assert any("en fazla 1 soru" in w.value for w in at.warning)


def test_cevaptaki_gorsel_ve_baglanti_gosterilmez(ortam):
    at = _uygulama(cevap="Sonuç ![x](https://e.invalid/?d=gizli) ve [tıkla](https://e.invalid/oltalama).")
    at.run()
    at.chat_input[0].set_value("soru").run()
    metinler = " ".join(m.value for m in at.markdown)
    assert "e.invalid/?d=gizli" not in metinler
    assert "](" not in metinler
    assert "[görsel kaldırıldı]" in metinler


def test_soru_kutusu_uzunlugu_sinirli(ortam):
    at = _uygulama()
    at.run()
    assert at.chat_input[0].max_chars == 1_000


def test_guvenli_md():
    temiz = gorsel.guvenli_md(
        "a ![x](https://e.invalid/?d=1) [t](javascript:alert(1)) ![r][1] <https://e.invalid/o> www.e.invalid/p\n"
        "[1]: https://e.invalid/r.png"
    )
    assert "](" not in temiz
    assert "![" not in temiz
    assert "[1]:" not in temiz
    assert "<https" not in temiz
    assert "`www.e.invalid/p`" in temiz
    assert gorsel.guvenli_md("`https://e.invalid/kod`") == "`https://e.invalid/kod`"
    assert gorsel.guvenli_md("MTTR 12,7 saat.") == "MTTR 12,7 saat."


def test_teknik_ayrinti_sifreli_demoda_gosterilmez(ortam):
    ortam.setenv("DEMO_SIFRE", "s")
    at = _uygulama()
    at.session_state["demo_giris"] = True
    at.session_state["mesajlar"] = [
        {"rol": "user", "icerik": "soru"},
        {
            "rol": "assistant",
            "id": "abc",
            "sonuc": AgentResult(soru="soru", cevap="Hata.", durum="hata").model_dump(mode="json"),
            "teknik_hata": "APIStatusError: Error code: 402",
        },
    ]
    at.run()
    assert not any("Teknik ayrıntı" in e.label for e in at.expander)
    ortam.delenv("DEMO_SIFRE")
    at.run()
    assert any("Teknik ayrıntı" in e.label for e in at.expander)


def _meta_metni(at: AppTest) -> str:
    return " ".join(str(e.proto) for e in at.main if "ba-meta" in str(getattr(e, "proto", "")))


def test_motor_secici_yok_cevap_altinda_model_gorunur(ortam):
    at = _uygulama()
    at.run()
    assert not [s for s in at.selectbox if s.key == "motor_secici"]
    at.chat_input[0].set_value("soru").run()
    assert at.session_state["mesajlar"][-1]["model"] == "sahte-model"
    assert "sahte-model" in _meta_metni(at)
