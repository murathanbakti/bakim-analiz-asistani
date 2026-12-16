import json
from types import SimpleNamespace

import pandas as pd

from bakim.ariza_kodu.llm_siniflandirici import (
    LLMSiniflandirici,
    cevabi_coz,
    gerekce_coz,
    json_semasi,
    kullanici_mesaji,
    oyla,
    secilen_gerekce,
    sistem_mesaji,
)

KODLAR = pd.DataFrame(
    {
        "ariza_kodu": ["M01", "E01", "O02"],
        "ariza_kategorisi": ["Mekanik", "Elektrik", "Otomasyon"],
        "aciklama": ["Rulman hasarı", "Motor sargı arızası", "PLC / haberleşme hatası"],
    }
)


class SahteClient:
    """OpenAI istemcisinin `chat.completions.create` arayüzünü taklit eder."""

    def __init__(self, cevaplayici, reddet: tuple[str, ...] = ()):
        self.cevaplayici = cevaplayici
        self.reddet = set(reddet)
        self.istekler: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.istekler.append(kwargs)
        rf = kwargs.get("response_format", {})
        if "json_schema" in self.reddet and rf.get("type") == "json_schema":
            raise ValueError("response_format json_schema is not supported")
        if "temperature" in self.reddet and "temperature" in kwargs:
            raise ValueError("Unsupported value: 'temperature'")
        icerik = self.cevaplayici(kwargs["messages"][-1]["content"])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=icerik))],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=5),
        )


def anahtar_kelime(metin: str) -> str:
    son = metin.rsplit("Not:", 1)[-1].lower()
    if "rulman" in son:
        return json.dumps({"ariza_kodu": "M01"})
    if "sargı" in son:
        return json.dumps({"ariza_kodu": "E01"})
    return json.dumps({"ariza_kodu": "X99"})


def test_sistem_mesaji_tum_kodlari_ve_kisaltmalari_icerir():
    m = sistem_mesaji(KODLAR)
    for kod in KODLAR["ariza_kodu"]:
        assert kod in m
    assert "rlmn = rulman" in m


def test_few_shot_mesaji_ornekleri_icerir():
    m = kullanici_mesaji("rlmn sesi", [{"not": "rulman sesi var", "ariza_kodu": "M01"}])
    assert '"rulman sesi var" → M01' in m
    assert m.endswith("Not: rlmn sesi")


def test_json_semasi_kod_listesine_kisitli():
    sema = json_semasi(["M01", "E01"])
    assert sema["json_schema"]["schema"]["properties"]["ariza_kodu"]["enum"] == ["M01", "E01"]
    assert sema["json_schema"]["strict"] is True


def test_cevabi_coz_gecersiz_kodu_reddeder():
    gecerli = {"M01", "E01"}
    assert cevabi_coz('{"ariza_kodu": "M01"}', gecerli) == "M01"
    assert cevabi_coz('{"ariza_kodu": "m01 "}', gecerli) == "M01"
    assert cevabi_coz('{"ariza_kodu": "X99"}', gecerli) is None
    assert cevabi_coz("Kod: E01", gecerli) == "E01"
    assert cevabi_coz("bilmiyorum", gecerli) is None
    assert cevabi_coz(None, gecerli) is None
    assert cevabi_coz("[1, 2]", gecerli) is None


def test_oyla():
    assert oyla(["M01", "M01", "E01"]) == ("M01", 2 / 3)
    assert oyla(["M01", "M01", "M01"]) == ("M01", 1.0)
    assert oyla(["M01", "E01", None]) == (None, 1 / 3)
    assert oyla([None, None]) == (None, 0.0)


def test_siniflandirici_yapilandirilmis_cikti_ister_ve_oy_toplar():
    client = SahteClient(anahtar_kelime)
    s = LLMSiniflandirici(client, "sahte-model", KODLAR, oy_sayisi=3)
    assert s.siniflandir("rulman kafesi kırık") == ["M01", "M01", "M01"]
    assert s.siniflandir("bilinmeyen bir not") == [None, None, None]
    istek = client.istekler[0]
    assert istek["response_format"]["type"] == "json_schema"
    assert istek["model"] == "sahte-model"
    assert s.kullanim["prompt_tokens"] == 600


def test_sema_desteklenmezse_json_moduna_duser():
    client = SahteClient(anahtar_kelime, reddet=("json_schema",))
    s = LLMSiniflandirici(client, "m", KODLAR, oy_sayisi=1)
    assert s.siniflandir("motor sargı yanmış") == ["E01"]
    assert s.cikti_modu == "json_object"
    assert client.istekler[-1]["response_format"] == {"type": "json_object"}


def test_sicaklik_desteklenmezse_kaldirilir():
    client = SahteClient(anahtar_kelime, reddet=("temperature",))
    s = LLMSiniflandirici(client, "m", KODLAR, oy_sayisi=1)
    assert s.siniflandir("rulman") == ["M01"]
    assert s.sicaklik is None
    assert "temperature" not in client.istekler[-1]


def test_api_hatasi_none_doner_ve_sayilir():
    def patla(_):
        raise RuntimeError("baglanti yok")

    s = LLMSiniflandirici(SahteClient(patla), "m", KODLAR, oy_sayisi=2, bekleme=())
    assert s.siniflandir("rulman") == [None, None]
    assert s.hata_sayisi == 2
    assert s.son_hata == "RuntimeError"


def test_onbellek_tekrar_cagri_yapmaz(tmp_path):
    yol = tmp_path / "onbellek.json"
    client = SahteClient(anahtar_kelime)
    s = LLMSiniflandirici(client, "m", KODLAR, oy_sayisi=2, onbellek_yolu=yol)
    s.toplu(["rulman sesi", "motor sargı yanmış"])
    assert len(client.istekler) == 4
    assert yol.exists()

    client2 = SahteClient(anahtar_kelime)
    s2 = LLMSiniflandirici(client2, "m", KODLAR, oy_sayisi=2, onbellek_yolu=yol)
    assert s2.toplu(["rulman sesi", "motor sargı yanmış"]) == [["M01", "M01"], ["E01", "E01"]]
    assert client2.istekler == []


class SinirHatasi(Exception):
    status_code = 429


def test_hiz_sinirinda_bekleyip_yeniden_dener():
    sayac = {"n": 0}

    def once_sinir(metin):
        sayac["n"] += 1
        if sayac["n"] == 1:
            raise SinirHatasi("rate limited")
        return anahtar_kelime(metin)

    s = LLMSiniflandirici(SahteClient(once_sinir), "m", KODLAR, oy_sayisi=1, bekleme=(0.0,))
    assert s.siniflandir("rulman") == ["M01"]
    assert s.hata_sayisi == 0


def test_devre_kesici_art_arda_hatadan_sonra_cagri_yapmaz():
    def hep_sinir(_):
        raise SinirHatasi("spending cap")

    client = SahteClient(hep_sinir)
    s = LLMSiniflandirici(client, "m", KODLAR, oy_sayisi=1, bekleme=(), kesici_esigi=2)
    for _ in range(5):
        s.siniflandir("rulman")
    assert s.durduruldu
    assert len(client.istekler) == 2
    assert s.durum()["hata_turleri"] == {"SinirHatasi:429": 2}


def test_gerekce_modelden_gelir():
    assert gerekce_coz('{"ariza_kodu": "M01", "gerekce": "rulman kelimesi"}') == "rulman kelimesi"
    assert gerekce_coz('{"ariza_kodu": "M01"}') == ""
    assert gerekce_coz("Kod: M01") == ""
    assert secilen_gerekce([("M01", "rulman"), ("E01", "sargı"), ("M01", "yatak")], "M01") == "rulman"
    assert secilen_gerekce([("E01", "sargı")], "M01") == ""
