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


def test_bozuk_kota_dosyasi_o_gun_kotayi_kapatir(tmp_path):
    dosya = tmp_path / "kota.json"
    dosya.write_text("bozuk", encoding="utf-8")
    gun = date(2026, 12, 15)
    assert not demo_koruma.kota_kullan(dosya, gun, limit=3)
    assert not demo_koruma.kota_kullan(dosya, gun, limit=3)
    assert demo_koruma.kota_kullan(dosya, date(2026, 12, 16), limit=3)


def test_bozuk_kota_dosyasi_limitsizde_engellemez(tmp_path):
    dosya = tmp_path / "kota.json"
    dosya.write_text("bozuk", encoding="utf-8")
    assert demo_koruma.kota_kullan(dosya, date(2026, 12, 15), limit=0)


def test_kota_yazimi_sembolik_baglanti_hedefini_degistirmez(tmp_path):
    hedef = tmp_path / "baska_dosya.txt"
    hedef.write_text("dokunulmamali", encoding="utf-8")
    dosya = tmp_path / "kota.json"
    dosya.symlink_to(hedef)
    demo_koruma.kota_kullan(dosya, date(2026, 12, 15), limit=5)
    assert hedef.read_text(encoding="utf-8") == "dokunulmamali"
    assert not dosya.is_symlink()


def test_kota_dosyasi_uygulama_dizininde():
    assert demo_koruma.KOTA_DOSYASI.is_relative_to(demo_koruma.config.ROOT)


def test_sifre_bekleme_artar_ve_sinirlidir():
    assert [demo_koruma.sifre_bekleme_sn(n) for n in range(1, 7)] == [1, 2, 4, 8, 8, 8]


def test_surec_geneli_sifre_kilidi(monkeypatch):
    monkeypatch.setattr(demo_koruma, "_basarisiz_denemeler", demo_koruma.deque())
    for i in range(demo_koruma.SIFRE_GENEL_DAKIKA_SINIRI - 1):
        demo_koruma.basarisiz_sifre_kaydet(100.0 + i)
    assert not demo_koruma.sifre_kilitli(130.0)
    demo_koruma.basarisiz_sifre_kaydet(130.0)
    assert demo_koruma.sifre_kilitli(131.0)
    assert not demo_koruma.sifre_kilitli(200.0)


def test_oturum_limiti(monkeypatch, tmp_path):
    monkeypatch.setattr(demo_koruma, "KOTA_DOSYASI", tmp_path / "kota.json")
    monkeypatch.setenv("DEMO_OTURUM_LIMIT", "3")
    monkeypatch.setenv("DEMO_GUNLUK_LIMIT", "0")
    assert demo_koruma.soru_reddi(2) is None
    assert "en fazla 3" in demo_koruma.soru_reddi(3)


def test_limit_degeri_hataliysa_sinir_yok(monkeypatch):
    monkeypatch.setenv("DEMO_GUNLUK_LIMIT", "abc")
    assert demo_koruma.gunluk_limit() == 0
