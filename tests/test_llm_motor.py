import pytest

from bakim import llm

ENV_ADLARI = ["LLM_URL", "LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_REASONING_EFFORT", "GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_URL"]


@pytest.fixture(autouse=True)
def temiz_ortam(monkeypatch):
    for ad in ENV_ADLARI:
        monkeypatch.delenv(ad, raising=False)


def test_varsayilan_gemini_flash_lite_ve_medium():
    ayarlar = llm.baglanti_ayarlari()
    assert ayarlar["base_url"] == llm.GEMINI_URL
    assert ayarlar["model"] == "gemini-3.1-flash-lite"
    assert llm.ek_parametreler() == {"reasoning_effort": "medium"}


def test_model_ortamdan_degistirilebilir(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", ' "gemini-baska" ')
    assert llm.get_model() == "gemini-baska"


def test_anahtar_yalnizca_gemini_ucuna_ait_ayardan_alinir(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://baska-saglayici.local/v1")
    monkeypatch.setenv("LLM_API_KEY", "baska-anahtar")
    assert llm.baglanti_ayarlari()["api_key"] == ""
    monkeypatch.setenv("LLM_BASE_URL", llm.GEMINI_URL)
    assert llm.baglanti_ayarlari()["api_key"] == "baska-anahtar"
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-anahtari")
    assert llm.baglanti_ayarlari()["api_key"] == "gemini-anahtari"


def test_reasoning_effort_ezilebilir_ya_da_kaldirilabilir(monkeypatch):
    monkeypatch.setenv("LLM_REASONING_EFFORT", "high")
    assert llm.ek_parametreler()["reasoning_effort"] == "high"
    monkeypatch.setenv("LLM_REASONING_EFFORT", llm.REASONING_VARSAYILAN)
    assert "reasoning_effort" not in llm.ek_parametreler()


def test_llm_url_ile_ic_ag_ucuna_gider(monkeypatch):
    monkeypatch.setenv("LLM_URL", "https://llm.ic-ag.local/v1")
    monkeypatch.setenv("LLM_API_KEY", "ic-anahtar")
    monkeypatch.setenv("LLM_MODEL", "bakim-llm")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-anahtari")
    assert llm.baglanti_ayarlari() == {
        "base_url": "https://llm.ic-ag.local/v1",
        "api_key": "ic-anahtar",
        "model": "bakim-llm",
    }
    assert llm.ek_parametreler() == {}
    istemci = llm.get_client()
    assert str(istemci.base_url).startswith("https://llm.ic-ag.local/v1")
    assert istemci.api_key == "ic-anahtar"


def test_llm_url_yokken_eski_llm_model_gemini_modelini_degistirmez(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "gemini-3.8-flash")
    assert llm.get_model() == "gemini-3.1-flash-lite"


def test_llm_url_varken_model_zorunlu_ve_hata_dogru_ayari_soyler(monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://localhost:11434/v1")
    with pytest.raises(RuntimeError, match="LLM_MODEL"):
        llm.get_model()
    assert "LLM_MODEL" in llm.hata_aciklamasi(type("NotFoundError", (Exception,), {})("yok"))


def test_ic_ag_ucunda_reasoning_istenirse_eklenir(monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://localhost:8000/v1")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    assert llm.ek_parametreler() == {"reasoning_effort": "low"}
