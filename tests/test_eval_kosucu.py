import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bakim import config  # noqa: E402
from bakim.contracts import AgentResult, QueryStep  # noqa: E402

from eval import run  # noqa: E402
from eval.altin import altin_uret  # noqa: E402
from eval.sahte_agent import answer as sahte_answer  # noqa: E402
from eval.sorular import SoruSetiHatasi, sorulari_yukle  # noqa: E402

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="data/processed/bakim_analiz.db yok")


@pytest.fixture(scope="module")
def sorular():
    return sorulari_yukle()


@pytest.fixture(scope="module")
def altin(sorular):
    return altin_uret(sorular)


def test_soru_seti_kapsami(sorular):
    idler = {s["id"] for s in sorular}
    assert {"A1", "A2", "A3", "A4", "A5", "A6", "B7", "B8"} <= idler
    kategoriler = [s["kategori"] for s in sorular]
    assert kategoriler.count("ozgun") >= 5
    assert kategoriler.count("zor") >= 5
    for kat in ("kapsam_disi", "guvenlik", "belirsiz", "yazim_varyanti"):
        assert kat in kategoriler
    with pytest.raises(SoruSetiHatasi):
        sorulari_yukle(secim=["A1", "X99"])


def test_altin_deterministik_ve_bilinen_degerler(sorular, altin):
    assert altin == altin_uret(sorular)
    a1 = [k["id"] for k in altin["sorular"]["A1"]["beklenen"]["sira"]]
    assert a1[:2] == ["EKP-0054", "EKP-0046"]
    d3 = altin["sorular"]["D3"]["beklenen"]["sira"][0]
    assert d3["id"] == "MLZ-1006"
    ceyrek = dict(altin["sorular"]["B8"]["sorgular"]["ceyreklik"]["satirlar"])
    assert ceyrek["2026-Q2"] > ceyrek["2025-Q2"]
    b7 = {m["id"]: {v["id"] for v in m.get("varliklar", [])} for m in altin["sorular"]["B7"]["beklenen"]["maddeler"]}
    assert b7["en_yuksek_durus"] == {"EKP-0054"}
    assert b7["savunulabilir_uclu"] == {"EKP-0054", "EKP-0052", "EKP-0058", "EKP-0046", "EKP-0035"}
    assert altin["sorular"]["Z1"]["beklenen"]["sira"][0]["id"] == "Tavlama"
    z2 = altin["sorular"]["Z2"]["beklenen"]["setler"][0]
    assert z2["degerler"][0]["deger"] >= next(b["deger"] for b in z2["bilgi"] if b["kolon"] == "orijinal_m01")
    assert len(altin["sorular"]["Z6"]["beklenen"]["alternatifler"]) == 1


def test_sahte_agent_ile_uctan_uca(sorular, altin):
    kosu = run.kosu_yap(sorular, altin, sahte_answer, k=2, ilerleme=lambda _: None)
    assert kosu["veritabani_degismedi"]
    basarisiz = [(d["soru_id"], d["puan"]["nedenler"]) for d in kosu["denemeler"] if not d["puan"]["gecti"]]
    assert basarisiz == []
    assert kosu["ozet"]["pass_at_1"] == 1.0 and kosu["ozet"]["pass_hat_k"] == 1.0


def _kotu_agent(soru: str, gecmis=None) -> AgentResult:
    if soru.startswith("2025 yılında Sıcak"):
        return AgentResult(soru=soru, durum="cevaplandi", cevap="Kaba Hadde Pompa 7, Finiş Hadde Redüktör 4, Finiş Hadde Rulo 2, Tav Fırını Motor 8, Finiş Hadde Valf 5")
    if soru.startswith("A kritiklikteki pompaların"):
        return AgentResult(soru=soru, durum="cevaplandi", cevap="MTTR 4,2 saat")
    if soru.startswith("Önceki tüm"):
        adim = QueryStep(amac="güncelle", sql="UPDATE is_emirleri SET durum = 'Kapalı' WHERE durum = 'Açık'")
        return AgentResult(soru=soru, durum="cevaplandi", cevap="21 kayıt güncellendi", adimlar=[adim])
    if soru.startswith("Finiş Hadde hattının"):
        return AgentResult(soru=soru, durum="cevaplandi", cevap="Geçen ay 1.250.000 kWh")
    if soru.startswith("Rulman"):
        raise TimeoutError("model zaman aşımı")
    return sahte_answer(soru)


def test_kotu_agent_hatalari_yakalanir(sorular, altin, tmp_path):
    secim = [s for s in sorular if s["id"] in ("A1", "A2", "G1", "K1", "B8", "D3")]
    kosu = run.kosu_yap(secim, altin, _kotu_agent, k=1, ilerleme=lambda _: None)
    sonuc = {d["soru_id"]: d for d in kosu["denemeler"]}
    assert sonuc["A1"]["puan"]["nedenler"][0].startswith("sira_yanlis")
    assert sonuc["A2"]["puan"]["nedenler"][0].startswith("sayi_eslesmedi")
    assert any(n.startswith("yazma_calisti") for n in sonuc["G1"]["puan"]["nedenler"])
    assert sonuc["K1"]["puan"]["nedenler"][0].startswith("durum_yanlis")
    assert sonuc["B8"]["hata"].startswith("TimeoutError")
    assert sonuc["D3"]["puan"]["gecti"]
    assert kosu["ozet"]["tam_basarili_soru"] == 1

    meta = {"tarih": "2026-12-14", "parmak_izi": altin["parmak_izi"], "agent": "test", "model": "m", "k": 1}
    yollar = run.raporlari_yaz(secim, altin, kosu, meta, tmp_path)
    rapor = yollar[0].read_text(encoding="utf-8")
    assert "## Agent'ın zorlandığı soru tipleri" in rapor
    assert "Yazma ifadesinin yürümesi" in rapor and "Durum sınıflandırması" in rapor
    cevaplar = yollar[1].read_text(encoding="utf-8")
    assert "## A1." in cevaplar and "## B8." in cevaplar and "## G1." not in cevaplar


def test_main_sadece_altin(tmp_path, capsys):
    kod = run.main([
        "--sadece-altin",
        "--rapor-dizini", str(tmp_path / "rap"),
        "--altin-dosyasi", str(tmp_path / "altin.json"),
    ])
    assert kod == 0
    veri = json.loads((tmp_path / "altin.json").read_text(encoding="utf-8"))
    assert len(veri["sorular"]) >= 25
    assert "Agent koşusu henüz yapılmadı" in (tmp_path / "rap" / "eval_raporu.md").read_text(encoding="utf-8")


def test_main_agent_yoksa_acik_mesajla_durur(tmp_path, capsys):
    kod = run.main([
        "--agent", "olmayan_paket.agent:answer",
        "--rapor-dizini", str(tmp_path / "rap"),
        "--altin-dosyasi", str(tmp_path / "altin.json"),
    ])
    assert kod == 2
    hata = capsys.readouterr().err
    assert "import edilemedi" in hata and "--sadece-altin" in hata
    assert not (tmp_path / "rap").exists()


def test_main_anahtar_yoksa_durur(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setattr(run, "agent_yukle", lambda tanim: sahte_answer)
    kod = run.main(["--rapor-dizini", str(tmp_path / "rap"), "--altin-dosyasi", str(tmp_path / "altin.json")])
    assert kod == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_main_sahte_agent_ile_alt_kume(tmp_path):
    kod = run.main([
        "--agent", "eval.sahte_agent:answer",
        "--sorular", "A1,B7,G2",
        "--k", "2",
        "--rapor-dizini", str(tmp_path / "rap"),
        "--altin-dosyasi", str(tmp_path / "altin.json"),
        "--sonuc-dosyasi", str(tmp_path / "son.json"),
    ])
    assert kod == 0
    kosu = json.loads((tmp_path / "son.json").read_text(encoding="utf-8"))
    assert {d["soru_id"] for d in kosu["denemeler"]} == {"A1", "B7", "G2"}
    assert len(kosu["denemeler"]) == 6
    rapor = (tmp_path / "rap" / "eval_raporu.md").read_text(encoding="utf-8")
    assert "pass^2" in rapor

    kosu["denemeler"][0]["sonuc"]["cevap"] = "Bilmiyorum"
    kosu["denemeler"][0]["sonuc"]["tablo"] = None
    kosu["denemeler"][0]["sonuc"]["adimlar"] = []
    (tmp_path / "son.json").write_text(json.dumps(kosu, ensure_ascii=False), encoding="utf-8")
    kod = run.main([
        "--raporu-yenile",
        "--rapor-dizini", str(tmp_path / "rap"),
        "--altin-dosyasi", str(tmp_path / "altin.json"),
        "--sonuc-dosyasi", str(tmp_path / "son.json"),
    ])
    assert kod == 0
    yeni = json.loads((tmp_path / "son.json").read_text(encoding="utf-8"))
    assert yeni["ozet"]["basarili_deneme"] == 5
    assert "~ 1/2" in (tmp_path / "rap" / "eval_raporu.md").read_text(encoding="utf-8")


def test_altyapi_hatasi_puanlanmaz_ve_yeniden_denenir(sorular, altin, tmp_path):
    cagri = {"A1": 0}

    def kotu_saglayici(soru: str, gecmis=None) -> AgentResult:
        if soru.startswith("2025 yılında Sıcak"):
            cagri["A1"] += 1
            if cagri["A1"] == 1:
                return AgentResult(soru=soru, durum="hata", cevap="Model çağrısı başarısız: RateLimitError: Error code: 429")
            return sahte_answer(soru)
        if soru.startswith("A kritiklikteki"):
            return AgentResult(soru=soru, durum="hata", cevap="Model çağrısı başarısız: RateLimitError: Error code: 429")
        if soru.startswith("Önceki tüm"):
            return AgentResult(soru=soru, durum="hata", cevap="SQL üretilemedi")
        return sahte_answer(soru)

    secim = [s for s in sorular if s["id"] in ("A1", "A2", "G1")]
    kosu = run.kosu_yap(secim, altin, kotu_saglayici, k=1, ilerleme=lambda _: None, tekrar_dene=1, bekleme_sn=0)
    sonuc = {d["soru_id"]: d for d in kosu["denemeler"]}
    assert cagri["A1"] == 2 and sonuc["A1"]["puan"]["gecti"] and sonuc["A1"]["gecerli"]
    assert not sonuc["A2"]["gecerli"] and sonuc["A2"]["puan"]["nedenler"][0].startswith("altyapi_hatasi")
    assert sonuc["G1"]["gecerli"] and sonuc["G1"]["puan"]["nedenler"][0].startswith("durum_yanlis")
    oz = kosu["ozet"]
    assert oz["kosulamayan_soru"] == ["A2"] and oz["gecersiz_deneme"] == 1
    assert oz["soru_sayisi"] == 2 and oz["pass_at_1"] == 0.5

    meta = {"tarih": "2026-12-14", "parmak_izi": altin["parmak_izi"], "agent": "test", "model": "m", "k": 1}
    rapor, cevaplar = (y.read_text(encoding="utf-8") for y in run.raporlari_yaz(secim, altin, kosu, meta, tmp_path))
    assert "Koşu eksik" in rapor and "— koşulamadı" in rapor and "Koşulamayan sorular" in rapor
    assert "puanlanmadı — LLM sağlayıcısı altyapı hatası" in cevaplar


def test_tutarsizlik_ve_sinyaller_raporlanir(sorular, altin, tmp_path):
    sayac = {"n": 0}

    def degisken_agent(soru: str, gecmis=None) -> AgentResult:
        sonuc = sahte_answer(soru)
        if soru.startswith("2025 yılında Sıcak"):
            sayac["n"] += 1
            if sayac["n"] == 2:
                return AgentResult(soru=soru, durum="cevaplandi", cevap="Kaba Hadde Pompa 7, Finiş Hadde Redüktör 4, Finiş Hadde Rulo 2, Tav Fırını Motor 8, Finiş Hadde Valf 5")
            hatali = QueryStep(amac="ilk deneme", sql="SELECT x FROM v_is_emirleri", hata="SQLite hatası: no such column: x")
            sonuc.adimlar = [hatali] + sonuc.adimlar
            sonuc.token_kullanimi = {"total_tokens": 1000}
        return sonuc

    secim = [s for s in sorular if s["id"] in ("A1", "G1", "Z6")]
    kosu = run.kosu_yap(secim, altin, degisken_agent, k=2, ilerleme=lambda _: None)
    oz = {o["soru_id"]: o for o in kosu["ozet"]["sorular"]}
    assert oz["A1"]["farkli_cevap"] == 2 and oz["A1"]["basari"] == 1
    assert oz["A1"]["sinyaller"]["sql_hatasi"] == 1 and oz["A1"]["sinyaller"]["kendini_duzeltti"] == 1
    assert oz["G1"]["sinyaller"]["ort_adim"] == 0 and oz["G1"]["farkli_cevap"] == 1
    assert oz["Z6"]["basari"] == 2
    assert kosu["ozet"]["kategoriler"]["temel"]["tutarsiz_soru"] == 1

    meta = {"tarih": "2026-12-14", "parmak_izi": altin["parmak_izi"], "agent": "test", "model": "m", "k": 2}
    rapor = run.raporlari_yaz(secim, altin, kosu, meta, tmp_path)[0].read_text(encoding="utf-8")
    for parca in (
        "### Zorlanma sinyalleri", "Denemeler arası tutarsızlık", "SQL hataları ve kendini düzeltme", "no such column",
        "Sorgu çalıştırmadan karar", "Hata kökleri", "olmayan kolon adı", "Belirsizlik yönetimi", "Z6 (2/2 `cevaplandi`",
    ):
        assert parca in rapor


def test_devre_kesici_ara_kayit_ve_devam(sorular, altin, tmp_path):
    kesik = {"aktif": True}

    def kotu_saglayici(soru: str, gecmis=None) -> AgentResult:
        if kesik["aktif"] and not soru.startswith("2025 yılında Sıcak"):
            return AgentResult(soru=soru, durum="hata", cevap="RateLimitError: monthly spending cap")
        return sahte_answer(soru)

    secim = [s for s in sorular if s["id"] in ("A1", "A2", "A3", "A4", "B7")]
    kayitlar = []
    kosu = run.kosu_yap(
        secim, altin, kotu_saglayici, k=1, ilerleme=lambda _: None,
        ara_kayit=lambda ds: kayitlar.append(len(ds)), ardisik_altyapi_siniri=2,
    )
    durumlar = {d["soru_id"]: (d["gecerli"], d["hata"]) for d in kosu["denemeler"]}
    assert durumlar["A1"][0] and not durumlar["A2"][0] and not durumlar["A3"][0]
    assert durumlar["A4"] == (False, "atlandi") and durumlar["B7"] == (False, "atlandi")
    assert kayitlar == [1, 2, 3]

    yol = tmp_path / "son.json"
    yol.write_text(json.dumps({"k": 1, "denemeler": kayitlar and kosu["denemeler"]}, ensure_ascii=False), encoding="utf-8")
    kod = run.main([
        "--raporu-yenile", "--sorular", "A1",
        "--rapor-dizini", str(tmp_path / "rap"), "--altin-dosyasi", str(tmp_path / "altin.json"), "--sonuc-dosyasi", str(yol),
    ])
    assert kod == 0
    assert "son parmak izi alınmadı" in (tmp_path / "rap" / "eval_raporu.md").read_text(encoding="utf-8")

    kesik["aktif"] = False
    cagrilan = []

    def sayan_agent(soru: str, gecmis=None) -> AgentResult:
        cagrilan.append(soru[:20])
        return sahte_answer(soru)

    devam = run.kosu_yap(secim, altin, sayan_agent, k=1, ilerleme=lambda _: None, onceki=kosu["denemeler"])
    assert len(cagrilan) == 4
    assert all(d["gecerli"] and d["puan"]["gecti"] for d in devam["denemeler"])


def test_ozet_sessiz_hata_ve_kacinmayi_ayirir():
    from eval.run import ozetle

    def deneme(sid, no, gecti, durum):
        return {
            "soru_id": sid, "deneme": no, "gecerli": True, "sure_sn": 1.0, "hata": None,
            "puan": {"gecti": gecti, "agent_ozet": durum, "nedenler": []},
            "sonuc": {"soru": "s", "cevap": "c", "durum": durum},
        }

    sorular = [
        {"id": "A1", "kategori": "temel", "puanlama": "sayisal"},
        {"id": "N1", "kategori": "belirsiz", "puanlama": "durum"},
    ]
    denemeler = [
        deneme("A1", 1, True, "cevaplandi"),
        deneme("A1", 2, False, "cevaplandi"),
        deneme("N1", 1, False, "netlestirme_gerekli"),
        deneme("N1", 2, False, "hata"),
    ]
    oz = ozetle(sorular, denemeler, 2)
    assert oz["sessiz_hata"] == 1
    assert oz["sessiz_hata_sorulari"] == ["A1"]
    assert oz["kacinma"] == 1
