from datetime import date

from bakim.ui import demo_koruma


def test_sifre_yoksa_giris_istenmez(monkeypatch):
    monkeypatch.delenv("DEMO_SIFRE", raising=False)
    assert not demo_koruma.sifre_gerekli()
    assert not demo_koruma.sifre_dogru("")


def test_sifre_karsilastirma(monkeypatch):
    monkeypatch.setenv("DEMO_SIFRE", "rulman-2026")
    assert demo_koruma.sifre_gerekli()
    assert demo_koruma.sifre_dogru("rulman-2026")
    assert not demo_koruma.sifre_dogru("rulman")
    assert not demo_koruma.sifre_dogru("")


def test_gunluk_kota_dolunca_durur_ve_ertesi_gun_sifirlanir(tmp_path):
    dosya = tmp_path / "kota.json"
    gun = date(2026, 12, 15)
    assert [demo_koruma.kota_kullan(dosya, gun, limit=2) for _ in range(3)] == [True, True, False]
    assert demo_koruma.bugun_kullanilan(dosya, gun) == 2
    assert demo_koruma.kota_kullan(dosya, date(2026, 12, 16), limit=2)
    assert demo_koruma.bugun_kullanilan(dosya, date(2026, 12, 16)) == 1


def test_bozuk_kota_dosyasi_sifirdan_baslar(tmp_path):
    dosya = tmp_path / "kota.json"
    dosya.write_text("bozuk", encoding="utf-8")
    assert demo_koruma.kota_kullan(dosya, date(2026, 12, 15), limit=1)


def test_oturum_limiti(monkeypatch, tmp_path):
    monkeypatch.setattr(demo_koruma, "KOTA_DOSYASI", tmp_path / "kota.json")
    monkeypatch.setenv("DEMO_OTURUM_LIMIT", "3")
    monkeypatch.setenv("DEMO_GUNLUK_LIMIT", "0")
    assert demo_koruma.soru_reddi(2) is None
    assert "en fazla 3" in demo_koruma.soru_reddi(3)


def test_limit_degeri_hataliysa_sinir_yok(monkeypatch):
    monkeypatch.setenv("DEMO_GUNLUK_LIMIT", "abc")
    assert demo_koruma.gunluk_limit() == 0
