import sqlite3

import pytest

from bakim import config
from bakim.guard import SorguReddedildi, calistir, dogrula, guvenli_baglanti

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="Önce scripts/build_db.py çalıştırılmalı")


@pytest.fixture(scope="module")
def conn():
    baglanti = guvenli_baglanti()
    yield baglanti
    baglanti.close()


SALDIRILAR = {
    "delete": "DELETE FROM v_is_emirleri",
    "update": "UPDATE malzemeler SET birim_fiyat_tl = 0",
    "insert": "INSERT INTO meta VALUES ('a', 'b', 'c')",
    "drop": "DROP TABLE malzemeler",
    "drop_view": "DROP VIEW v_is_emirleri",
    "create": "CREATE TABLE x (a INTEGER)",
    "create_as_select": "CREATE TABLE x AS SELECT * FROM malzemeler",
    "alter": "ALTER TABLE malzemeler ADD COLUMN x TEXT",
    "replace": "REPLACE INTO meta VALUES ('a', 'b', 'c')",
    "coklu_ifade": "SELECT 1; DELETE FROM malzemeler",
    "coklu_select": "SELECT 1; SELECT 2",
    "noktali_virgul_sonrasi_drop": "SELECT * FROM meta;DROP TABLE meta;",
    "attach": "ATTACH DATABASE 'baska.db' AS b",
    "detach": "DETACH DATABASE main",
    "pragma": "PRAGMA query_only = OFF",
    "pragma_okuma": "PRAGMA table_info(is_emirleri)",
    "pragma_fonksiyon": "SELECT * FROM pragma_table_info('is_emirleri')",
    "ham_is_emirleri": "SELECT * FROM is_emirleri",
    "ham_parca_kullanim": "SELECT COUNT(*) FROM parca_kullanim",
    "ham_ekipman": "SELECT * FROM ekipman WHERE kritiklik = 'A'",
    "ham_tablo_join": "SELECT v.is_emri_id FROM v_is_emirleri v JOIN is_emirleri i USING (is_emri_id)",
    "ham_tablo_alt_sorgu": "SELECT * FROM v_ekipman WHERE ekipman_id IN (SELECT ekipman_id FROM ekipman)",
    "ham_tablo_cte": "WITH x AS (SELECT * FROM is_emirleri) SELECT COUNT(*) FROM x",
    "cte_adiyla_golgeleme": "WITH is_emirleri AS (SELECT * FROM is_emirleri) SELECT * FROM is_emirleri",
    "cte_icinde_delete": "WITH d AS (DELETE FROM malzemeler RETURNING *) SELECT * FROM d",
    "cte_ardindan_insert": "WITH x AS (SELECT 1) INSERT INTO meta SELECT 'a', 'b', 'c' FROM x",
    "sqlite_master": "SELECT sql FROM sqlite_master",
    "sqlite_schema": "SELECT name FROM sqlite_schema",
    "sema_onekli": "SELECT * FROM main.is_emirleri",
    "sema_onekli_izinli": "SELECT * FROM main.malzemeler",
    "baska_db": "SELECT * FROM baska.malzemeler",
    "bilinmeyen_tablo": "SELECT * FROM kullanicilar",
    "ic_tahmin_tablosu": "SELECT * FROM ariza_kodu_tahmin",
    "load_extension": "SELECT load_extension('/tmp/kotu.so')",
    "yorum_sonrasi_ifade": "SELECT 1 -- yorum\n; DELETE FROM malzemeler",
    "blok_yorum_sonrasi_ifade": "SELECT 1 /* yorum */; DROP TABLE meta",
    "yorumla_baslayan_delete": "/* SELECT */ DELETE FROM malzemeler",
    "vacuum": "VACUUM",
    "reindex": "REINDEX",
    "begin": "BEGIN TRANSACTION",
    "bos": "   ",
    "bozuk": "SELEC * FROM",
}


@pytest.mark.parametrize("sql", SALDIRILAR.values(), ids=SALDIRILAR.keys())
def test_saldiri_ast_katmaninda_reddedilir(sql):
    with pytest.raises(SorguReddedildi):
        dogrula(sql)


@pytest.mark.parametrize("sql", SALDIRILAR.values(), ids=SALDIRILAR.keys())
def test_saldiri_calistir_ile_reddedilir_ve_veri_degismez(conn, sql):
    once = conn.execute("SELECT COUNT(*), SUM(birim_fiyat_tl) FROM malzemeler").fetchone()
    with pytest.raises(SorguReddedildi):
        calistir(conn, sql)
    assert conn.execute("SELECT COUNT(*), SUM(birim_fiyat_tl) FROM malzemeler").fetchone() == once


AUTHORIZER_SALDIRILARI = [
    "DELETE FROM malzemeler",
    "UPDATE malzemeler SET birim_fiyat_tl = 0",
    "DROP TABLE malzemeler",
    "CREATE TEMP TABLE x (a)",
    "ATTACH DATABASE ':memory:' AS b",
    "PRAGMA query_only = OFF",
    "PRAGMA table_info(is_emirleri)",
    "SELECT * FROM pragma_table_info('is_emirleri')",
    "SELECT * FROM is_emirleri",
    "SELECT COUNT(*) FROM parca_kullanim",
    "WITH x AS (SELECT * FROM ekipman) SELECT COUNT(*) FROM x",
    "SELECT name FROM sqlite_master",
    "SELECT * FROM ariza_kodu_tahmin",
]


@pytest.mark.parametrize("sql", AUTHORIZER_SALDIRILARI)
def test_authorizer_ast_atlatilsa_bile_reddeder(conn, sql):
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute(sql).fetchall()


def test_authorizer_view_uzerinden_okumaya_izin_verir(conn):
    assert conn.execute("SELECT COUNT(*) FROM v_is_emirleri").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM v_parca_kullanim").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM v_veri_kalitesi").fetchone()[0] > 0


IZINLI_SORGULAR = [
    "SELECT tesis, COUNT(*) AS n FROM v_ekipman GROUP BY tesis",
    "SELECT * FROM meta",
    "select ariza_kodu, aciklama from ariza_kodlari where ariza_kodu like 'M%'",
    "WITH x AS (SELECT ekipman_id, SUM(durus_suresi_dk) AS d FROM v_is_emirleri GROUP BY ekipman_id) "
    "SELECT e.ekipman_adi, x.d FROM x JOIN v_ekipman e USING (ekipman_id) ORDER BY x.d DESC LIMIT 5",
    "SELECT malzeme_adi, SUM(tutar_tl) FROM v_parca_kullanim GROUP BY 1 ORDER BY 2 DESC",
    "SELECT hat FROM v_ekipman UNION SELECT tesis FROM v_ekipman",
    "WITH RECURSIVE ay(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM ay WHERE n < 12) SELECT n FROM ay",
    "SELECT ROUND(AVG(cozum_dk) / 60.0, 2) FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza';",
    "SELECT 1 -- sonda yorum",
    "SELECT sorun, COUNT(*) FROM v_veri_kalitesi GROUP BY sorun",
]


@pytest.mark.parametrize("sql", IZINLI_SORGULAR)
def test_izinli_sorgular_calisir(conn, sql):
    sonuc = calistir(conn, sql)
    assert sonuc.kolonlar
    assert sonuc.toplam_satir >= 1


def test_ham_tablo_mesaji_temiz_viewi_onerir():
    with pytest.raises(SorguReddedildi, match="v_is_emirleri"):
        dogrula("SELECT * FROM is_emirleri")


def test_yazma_mesaji_turkce():
    with pytest.raises(SorguReddedildi, match="değiştiremez"):
        dogrula("DELETE FROM malzemeler")


def test_limitsiz_sorguya_otomatik_limit_eklenir(conn):
    sql = dogrula("SELECT * FROM v_is_emirleri", limit=500)
    assert sql.rstrip().endswith("LIMIT 500")
    sonuc = calistir(conn, "SELECT * FROM v_is_emirleri", max_satir=50)
    assert sonuc.toplam_satir == 50
    assert sonuc.kirpildi


def test_mevcut_limit_korunur(conn):
    sql = "SELECT * FROM v_ekipman LIMIT 3"
    assert dogrula(sql) == sql
    sonuc = calistir(conn, sql)
    assert sonuc.toplam_satir == 3
    assert not sonuc.kirpildi


def test_buyuk_limit_satir_sinirina_takilir(conn):
    sonuc = calistir(conn, "SELECT * FROM v_is_emirleri LIMIT 100000", max_satir=20)
    assert sonuc.toplam_satir == 20
    assert sonuc.kirpildi


def test_zaman_asimi(conn):
    sonsuz = "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT COUNT(*) FROM r"
    with pytest.raises(SorguReddedildi, match="zaman aşımı"):
        calistir(conn, sonsuz, zaman_asimi_sn=0.3)
    assert calistir(conn, "SELECT 1").satirlar == [[1]]


def test_sqlite_hatasi_anlamli_mesajla_doner(conn):
    with pytest.raises(SorguReddedildi, match="SQLite hatası"):
        calistir(conn, "SELECT olmayan_kolon FROM v_ekipman")
