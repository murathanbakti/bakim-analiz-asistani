"""Örnek "yeni ay" partisinin uçtan uca testi: üret, kontrol et, analiz kopyasına ekle, view'larda doğrula."""

import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import date

import pytest

from bakim import config
from bakim.veri_kalitesi.calisma_alani import parti, parti_ekle, tam_veri
from bakim.veri_kalitesi.katman import veritabanina_yaz
from bakim.veri_kalitesi.motor import kontrol_et

pytestmark = pytest.mark.skipif(not config.RAW_DB_PATH.exists(), reason="Ham veri yok")

BUGUN = date(2026, 12, 14)
URETICI = config.ROOT / "scripts" / "ornek_yeni_parti.py"


@pytest.fixture(scope="module")
def parti_klasoru(tmp_path_factory):
    klasor = tmp_path_factory.mktemp("parti") / "2026-07"
    subprocess.run([sys.executable, str(URETICI), "--cikti", str(klasor)], check=True, capture_output=True)
    return klasor


@pytest.fixture(scope="module")
def beklenen(parti_klasoru):
    return json.loads((parti_klasoru / "beklenen_hatalar.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sonuc(parti_klasoru):
    alan = parti(parti_klasoru, config.RAW_DB_PATH)
    try:
        return kontrol_et(alan, bugun=BUGUN)
    finally:
        alan.kapat()


def kategori(sonuc, tablo: str, kayit_id: str) -> str | None:
    if any(k.tablo == tablo and k.kayit_id == kayit_id for k in sonuc.dislanan(tablo)):
        return "karantina"
    if any(b.tablo == tablo and b.kayit_id == kayit_id and b.siddet == "isaretle" for b in sonuc.bulgular):
        return "isaretle"
    if any(d.tablo == tablo and d.kayit_id == kayit_id for d in sonuc.duzeltmeler):
        return "otomatik_duzelt"
    return None


def test_parti_gercekci_boyutta(parti_klasoru, beklenen):
    meta = json.loads((parti_klasoru / "parti.json").read_text(encoding="utf-8"))
    assert meta["donem"] == "2026-07"
    assert 250 <= meta["is_emri"] <= 260
    assert meta["parca_kullanim"] > 100
    hatalar = {b["beklenen_kural"] for b in beklenen}
    assert {"mukerrer_icerik", "ekipman_referansi", "zaman_tutarsiz", "ekip_yazimi", "ariza_kodu_bos",
            "durus_negatif"} <= hatalar


def test_uretici_deterministik(parti_klasoru, tmp_path):
    ikinci = tmp_path / "tekrar"
    subprocess.run([sys.executable, str(URETICI), "--cikti", str(ikinci)], check=True, capture_output=True)
    for dosya in ("is_emirleri.csv", "parca_kullanim.csv", "beklenen_hatalar.json"):
        assert (ikinci / dosya).read_bytes() == (parti_klasoru / dosya).read_bytes()


def test_her_enjekte_hata_dogru_kurala_ve_kategoriye_duser(sonuc, beklenen):
    for hata in beklenen:
        kurallar = {b.kural_id for b in sonuc.bulgular if b.tablo == hata["tablo"] and b.kayit_id == hata["kayit_id"]}
        kurallar |= {d.kural_id for d in sonuc.duzeltmeler if d.tablo == hata["tablo"] and d.kayit_id == hata["kayit_id"]}
        assert hata["beklenen_kural"] in kurallar, hata
        assert kategori(sonuc, hata["tablo"], hata["kayit_id"]) == hata["beklenen_kategori"], hata


def test_enjekte_edilmeyen_kayitlarda_yalnizca_acik_is_emri(sonuc, beklenen):
    enjekte = {(b["tablo"], b["kayit_id"]) for b in beklenen}
    digerleri = {b.kural_id for b in sonuc.bulgular if (b.tablo, b.kayit_id) not in enjekte}
    assert digerleri <= {"acik_is_emri"}


def test_ozet_sayilari(sonuc, beklenen):
    beklenen_karantina = sum(1 for b in beklenen if b["beklenen_kategori"] == "karantina" and b["tablo"] == "is_emirleri")
    assert len(sonuc.dislanan()) == beklenen_karantina
    assert len(sonuc.dislanan("parca_kullanim")) == 2
    assert len(sonuc.duzeltmeler) == 4
    assert {o.kayit_id for o in sonuc.onay_kuyrugu} == {
        b["kayit_id"] for b in beklenen if b["beklenen_kural"] == "ariza_kodu_bos"
    }
    assert all(o.durum == "tahmin_bekliyor" for o in sonuc.onay_kuyrugu)


def test_onceki_aydan_tekrar_gelen_kayit_yakalanir(sonuc, beklenen):
    tekrar = next(b for b in beklenen if "önceki aydan" in b["hata"])
    detay = next(b.detay for b in sonuc.bulgular if b.kayit_id == tekrar["kayit_id"] and b.kural_id == "mukerrer_icerik")
    assert detay.startswith("Orijinal: IE-00")


def test_parti_analiz_kopyasina_eklenince_view_karantinayi_disler(parti_klasoru, beklenen, tmp_path):
    db = tmp_path / "analiz.db"
    shutil.copyfile(config.RAW_DB_PATH, db)
    conn = sqlite3.connect(db)
    eklenen = parti_ekle(conn, parti_klasoru)
    conn.executescript((config.ROOT / "sql" / "views.sql").read_text(encoding="utf-8"))
    conn.commit()
    tam = kontrol_et(tam_veri(db), bugun=BUGUN)
    veritabanina_yaz(conn, tam)
    conn.commit()

    karantina_ids = {b["kayit_id"] for b in beklenen if b["beklenen_kategori"] == "karantina" and b["tablo"] == "is_emirleri"}
    temmuz = conn.execute("SELECT COUNT(*) FROM v_is_emirleri WHERE ay = '2026-07'").fetchone()[0]
    assert temmuz == eklenen["is_emirleri"] - len(karantina_ids)
    assert conn.execute("SELECT COUNT(*) FROM v_is_emirleri WHERE ay < '2026-07'").fetchone()[0] == 4800

    gorunen = {r[0] for r in conn.execute("SELECT is_emri_id FROM v_is_emirleri")}
    assert not (karantina_ids - {"IE-004500"}) & gorunen
    assert conn.execute("SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_id = 'IE-004500'").fetchone()[0] == 1
    assert conn.execute("SELECT MIN(durus_suresi_dk) FROM v_is_emirleri").fetchone()[0] >= 0
    ekipler = {r[0] for r in conn.execute("SELECT DISTINCT ekip FROM v_is_emirleri")}
    assert ekipler == {"Mekanik Bakım", "Elektrik Bakım", "Otomasyon"}

    parca_karantina = {b["kayit_id"] for b in beklenen if b["tablo"] == "parca_kullanim"}
    gorunen_parca = {r[0] for r in conn.execute("SELECT kullanim_id FROM v_parca_kullanim")}
    assert not parca_karantina & gorunen_parca
    assert conn.execute("SELECT ekip FROM is_emirleri WHERE ekip = 'MEKANIK BAKIM' AND is_emri_id > 'IE-005000'").fetchone()
    conn.close()


def test_uretilmis_kolonlu_parti_sqlite_reddedilir(tmp_path):
    from bakim.veri_kalitesi.calisma_alani import GuvenilmeyenParti, parti_oku

    yol = tmp_path / "parti.sqlite"
    conn = sqlite3.connect(yol)
    conn.execute("CREATE TABLE is_emirleri (is_emri_id TEXT, agir TEXT GENERATED ALWAYS AS (upper(is_emri_id)) VIRTUAL)")
    conn.execute("INSERT INTO is_emirleri (is_emri_id) VALUES ('IE-1')")
    conn.commit()
    conn.close()
    with pytest.raises(GuvenilmeyenParti, match="üretilmiş kolon"):
        parti_oku(yol)


def test_bozuk_parti_sqlite_reddedilir(tmp_path):
    from bakim.veri_kalitesi.calisma_alani import parti_oku

    yol = tmp_path / "parti.sqlite"
    yol.write_bytes(b"SQLite format 3\x00" + b"\x00" * 200)
    with pytest.raises((sqlite3.DatabaseError, ValueError)):
        parti_oku(yol)
