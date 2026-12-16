"""Veri kalitesi hattının birim testleri: katalog, her kural tipi, kararlar, alarmlar ve view katmanı."""

import csv
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from bakim import config
from bakim.veri_kalitesi import gecmis
from bakim.veri_kalitesi.calisma_alani import kolonlar, parti, tam_veri
from bakim.veri_kalitesi.kararlar import KararHatasi, karar_olustur
from bakim.veri_kalitesi.katalog import VARSAYILAN_KATALOG, KatalogHatasi, katalog_yukle, kural_olustur
from bakim.veri_kalitesi.katman import veritabanina_yaz
from bakim.veri_kalitesi.motor import anahtar, kontrol_et, standart_yazim

BUGUN = date(2026, 12, 14)
VIEWS_SQL = config.ROOT / "sql" / "views.sql"


def ie(**degisen) -> dict:
    kayit = {
        "is_emri_id": "IE-900001",
        "ekipman_id": "EKP-0001",
        "is_emri_tipi": "Arıza",
        "ariza_kodu": "M01",
        "oncelik": 2,
        "acilis_zamani": "2026-07-01 08:00",
        "baslama_zamani": "2026-07-01 09:00",
        "kapanis_zamani": "2026-07-01 12:00",
        "durus_suresi_dk": 60,
        "iscilik_saat": 3.0,
        "ekip": "Mekanik Bakım",
        "durum": "Kapalı",
        "aciklama": "rulman değişti",
    }
    kayit.update(degisen)
    return kayit


def pk(**degisen) -> dict:
    kayit = {"kullanim_id": "PK-900001", "is_emri_id": "IE-900001", "malzeme_kodu": "MLZ-1001", "adet": 1}
    kayit.update(degisen)
    return kayit


def mini_db(yol: Path, is_emirleri: list[dict] = (), parcalar: list[dict] = ()) -> Path:
    conn = sqlite3.connect(yol)
    conn.executescript(
        """
        CREATE TABLE ekipman (ekipman_id TEXT, ekipman_adi TEXT, tesis TEXT, hat TEXT, ekipman_tipi TEXT,
                              kritiklik TEXT, devreye_alma_tarihi TEXT);
        INSERT INTO ekipman VALUES ('EKP-0001', 'Motor 1', 'Sıcak Haddehane', 'Hat 1', 'Motor', 'A', '2015-01-01'),
                                   ('EKP-0002', 'Pompa 2', 'Sıcak Haddehane', 'Hat 1', 'Pompa', 'B', '2018-01-01');
        CREATE TABLE ariza_kodlari (ariza_kodu TEXT, ariza_kategorisi TEXT, aciklama TEXT);
        INSERT INTO ariza_kodlari VALUES ('M01', 'Mekanik', 'Rulman hasarı'), ('E01', 'Elektrik', 'Motor sargı');
        CREATE TABLE malzemeler (malzeme_kodu TEXT, malzeme_adi TEXT, birim_fiyat_tl INTEGER, stok_adedi INTEGER);
        INSERT INTO malzemeler VALUES ('MLZ-1001', 'Rulman', 4200, 10);
        CREATE TABLE is_emirleri (is_emri_id TEXT, ekipman_id TEXT, is_emri_tipi TEXT, ariza_kodu TEXT,
                                  oncelik INTEGER, acilis_zamani TEXT, baslama_zamani TEXT, kapanis_zamani TEXT,
                                  durus_suresi_dk INTEGER, iscilik_saat REAL, ekip TEXT, durum TEXT, aciklama TEXT);
        CREATE TABLE parca_kullanim (kullanim_id TEXT, is_emri_id TEXT, malzeme_kodu TEXT, adet INTEGER);
        """
    )
    for tablo, satirlar in (("is_emirleri", is_emirleri), ("parca_kullanim", parcalar)):
        liste = kolonlar(tablo)
        conn.executemany(
            f"INSERT INTO {tablo} VALUES ({', '.join('?' for _ in liste)})",
            [tuple(s[k] for k in liste) for s in satirlar],
        )
    conn.commit()
    conn.close()
    return yol


def parti_klasoru(yol: Path, is_emirleri: list[dict] = (), parcalar: list[dict] = ()) -> Path:
    yol.mkdir(parents=True, exist_ok=True)
    for tablo, satirlar in (("is_emirleri", is_emirleri), ("parca_kullanim", parcalar)):
        with (yol / f"{tablo}.csv").open("w", encoding="utf-8", newline="") as f:
            yazici = csv.DictWriter(f, fieldnames=kolonlar(tablo))
            yazici.writeheader()
            yazici.writerows({k: "" if s[k] is None else s[k] for k in kolonlar(tablo)} for s in satirlar)
    return yol


def parti_kontrol(tmp_path, is_emirleri=(), parcalar=(), onceki=(), onceki_parcalar=(), kararlar=None):
    referans = mini_db(tmp_path / "ref.db", onceki, onceki_parcalar)
    klasor = parti_klasoru(tmp_path / "parti", is_emirleri, parcalar)
    alan = parti(klasor, referans)
    try:
        return kontrol_et(alan, kararlar=kararlar, bugun=BUGUN)
    finally:
        alan.kapat()


def ihlaller(sonuc, kural_id: str) -> list[str]:
    return sorted(b.kayit_id for b in sonuc.bulgular if b.kural_id == kural_id)


class TestKatalog:
    def test_varsayilan_katalog_yuklenir(self):
        katalog = katalog_yukle()
        assert len(katalog.kurallar) >= 25
        assert {k.siddet for k in katalog.kurallar} == {"otomatik_duzelt", "karantina", "isaretle"}
        assert len(katalog.ozet) == 12

    def test_her_kural_bos_veride_hatasiz_calisir(self, tmp_path):
        sonuc = parti_kontrol(tmp_path)
        assert all(s.ihlal == 0 for s in sonuc.kural_sonuclari)

    def test_temiz_kayit_hicbir_kurala_takilmaz(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie()], [pk()])
        assert sonuc.bulgular == [] and sonuc.duzeltmeler == []

    @pytest.mark.parametrize(
        "tanim",
        [
            {"id": "a", "aciklama": "x", "tablo": "is_emirleri", "tip": "sql", "siddet": "kritik", "ele_alis": "x", "sql": "SELECT 1"},
            {"id": "a", "aciklama": "x", "tablo": "bilinmeyen", "tip": "sql", "siddet": "isaretle", "ele_alis": "x", "sql": "SELECT 1"},
            {"id": "a", "aciklama": "x", "tablo": "is_emirleri", "tip": "normalize", "siddet": "karantina", "ele_alis": "x",
             "kolon": "ekip", "degerler": ["A"]},
            {"id": "a", "aciklama": "x", "tablo": "is_emirleri", "tip": "aralik", "siddet": "isaretle"},
        ],
    )
    def test_hatali_kural_reddedilir(self, tanim):
        with pytest.raises(KatalogHatasi):
            kural_olustur(tanim)

    def test_tekrar_eden_kimlik_reddedilir(self, tmp_path):
        metin = VARSAYILAN_KATALOG.read_text(encoding="utf-8")
        yol = tmp_path / "kurallar.yaml"
        yol.write_text(metin + metin[metin.index("  - id: ekip_yazimi"):], encoding="utf-8")
        with pytest.raises(KatalogHatasi, match="Tekrar"):
            katalog_yukle(yol)


class TestNormalize:
    @pytest.mark.parametrize(
        "ham, beklenen",
        [
            ("MEKANIK BAKIM", "Mekanik Bakım"),
            ("  mekanik   bakım ", "Mekanik Bakım"),
            ("ELEKTRİK BAKIM", "Elektrik Bakım"),
            ("otomasyon", "Otomasyon"),
            ("Mekanik Bakım", None),
            ("Kaynak Atölyesi", None),
        ],
    )
    def test_standart_yazim(self, ham, beklenen):
        assert standart_yazim(ham, ("Mekanik Bakım", "Elektrik Bakım", "Otomasyon")) == beklenen

    def test_anahtar_turkce_karakteri_sadelestirir(self):
        assert anahtar("  Planlı   BAKIM ") == anahtar("planli bakım") == "planli bakim"

    def test_otomatik_duzeltme_denetim_kaydi_ve_kontrol_sirasi(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie(ekip="MEKANIK BAKIM"), ie(is_emri_id="IE-900002", ekip="Kaynak", durum="kapali")])
        duzeltmeler = {(d.kayit_id, d.kolon): (d.eski_deger, d.yeni_deger) for d in sonuc.duzeltmeler}
        assert duzeltmeler == {
            ("IE-900001", "ekip"): ("MEKANIK BAKIM", "Mekanik Bakım"),
            ("IE-900002", "durum"): ("kapali", "Kapalı"),
        }
        assert ihlaller(sonuc, "izinli_ekip") == ["IE-900002"]
        assert ihlaller(sonuc, "izinli_durum") == []


class TestKarantinaKurallari:
    def test_zorunlu_alan(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie(ekipman_id=None), ie(is_emri_id="IE-900002", durum="")])
        assert ihlaller(sonuc, "zorunlu_alanlar") == ["IE-900001", "IE-900002"]

    def test_izinli_degerler(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie(oncelik=5), ie(is_emri_id="IE-900002", is_emri_tipi="Revizyon")])
        assert ihlaller(sonuc, "izinli_oncelik") == ["IE-900001"]
        assert ihlaller(sonuc, "izinli_tip") == ["IE-900002"]

    def test_referans_butunlugu(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(ekipman_id="EKP-0999"), ie(is_emri_id="IE-900002", ariza_kodu="Z99")],
            [pk(malzeme_kodu="MLZ-9999"), pk(kullanim_id="PK-900002", is_emri_id="IE-YOK"),
             pk(kullanim_id="PK-900003", is_emri_id="IE-800001")],
            onceki=[ie(is_emri_id="IE-800001", acilis_zamani="2026-06-01 08:00")],
        )
        assert ihlaller(sonuc, "ekipman_referansi") == ["IE-900001"]
        assert ihlaller(sonuc, "ariza_kodu_referansi") == ["IE-900002"]
        assert ihlaller(sonuc, "malzeme_referansi") == ["PK-900001"]
        assert ihlaller(sonuc, "parca_is_emri_referansi") == ["PK-900002"]

    def test_aralik(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(durus_suresi_dk=-10), ie(is_emri_id="IE-900002", durus_suresi_dk="yok")],
            [pk(adet=0), pk(kullanim_id="PK-900002", adet=60), pk(kullanim_id="PK-900003", adet="iki")],
        )
        assert ihlaller(sonuc, "durus_negatif") == ["IE-900001", "IE-900002"]
        assert ihlaller(sonuc, "adet_aralik") == ["PK-900001", "PK-900003"]

    def test_tarih_bicimi(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(acilis_zamani="01.07.2026 08:00"), ie(is_emri_id="IE-900002", kapanis_zamani="2026-02-30 10:00"),
             ie(is_emri_id="IE-900003", baslama_zamani="2026-07-01T09:00")],
        )
        assert ihlaller(sonuc, "tarih_bicimi") == ["IE-900001", "IE-900002", "IE-900003"]
        assert ihlaller(sonuc, "gelecek_tarih") == []

    def test_gelecek_tarih(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie(kapanis_zamani="2027-01-02 10:00")])
        assert ihlaller(sonuc, "gelecek_tarih") == ["IE-900001"]

    def test_zaman_sirasi_ve_durum_kapanis(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(baslama_zamani="2026-07-01 07:00"), ie(is_emri_id="IE-900002", durum="Açık"),
             ie(is_emri_id="IE-900003", kapanis_zamani=None, iscilik_saat=None)],
        )
        assert ihlaller(sonuc, "baslama_acilistan_once") == ["IE-900001"]
        assert ihlaller(sonuc, "durum_kapanis_tutarliligi") == ["IE-900002", "IE-900003"]

    def test_id_tekilligi_onceki_veri_ve_parti_ici(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(is_emri_id="IE-800001"), ie(is_emri_id="IE-900002"),
             ie(is_emri_id="IE-900002", acilis_zamani="2026-07-02 08:00", baslama_zamani="2026-07-02 09:00",
                kapanis_zamani="2026-07-02 12:00")],
            onceki=[ie(is_emri_id="IE-800001", acilis_zamani="2026-06-01 08:00")],
        )
        satirlar = sorted((b.kayit_id, b.satir) for b in sonuc.bulgular if b.kural_id == "is_emri_id_tekil")
        assert satirlar == [("IE-800001", 1), ("IE-900002", 3)]

    def test_icerik_mukerrerligi_onceki_veri_ve_parti_ici(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [ie(is_emri_id="IE-900001"), ie(is_emri_id="IE-900002"),
             ie(is_emri_id="IE-900003", acilis_zamani="2026-06-01 08:00")],
            onceki=[ie(is_emri_id="IE-800001", acilis_zamani="2026-06-01 08:00")],
        )
        assert ihlaller(sonuc, "mukerrer_icerik") == ["IE-900002", "IE-900003"]
        detay = {b.kayit_id: b.detay for b in sonuc.bulgular if b.kural_id == "mukerrer_icerik"}
        assert detay == {"IE-900002": "Orijinal: IE-900001", "IE-900003": "Orijinal: IE-800001"}

    def test_tam_kapsamda_ilk_kayit_tutulur(self, tmp_path):
        db = mini_db(tmp_path / "tam.db", [ie(), ie(is_emri_id="IE-900002"), ie(is_emri_id="IE-900002", durus_suresi_dk=5)])
        alan = tam_veri(db)
        sonuc = kontrol_et(alan, bugun=BUGUN)
        assert ihlaller(sonuc, "mukerrer_icerik") == ["IE-900002"]
        assert [(b.kayit_id, b.satir) for b in sonuc.bulgular if b.kural_id == "is_emri_id_tekil"] == [("IE-900002", 3)]
        assert sonuc.analize_giren() == 1


class TestIsaretleKurallari:
    def test_isaretler(self, tmp_path):
        sonuc = parti_kontrol(
            tmp_path,
            [
                ie(is_emri_id="IE-900001", kapanis_zamani="2026-07-01 08:30", durus_suresi_dk=0),
                ie(is_emri_id="IE-900002", durus_suresi_dk=500),
                ie(is_emri_id="IE-900003", durum="Beklemede", kapanis_zamani=None, iscilik_saat=None),
                ie(is_emri_id="IE-900004", durus_suresi_dk=3000, kapanis_zamani="2026-07-04 08:00", iscilik_saat=-2.0),
                ie(is_emri_id="IE-900005", iscilik_saat=None, durus_suresi_dk=61),
                ie(is_emri_id="IE-900006", is_emri_tipi="Planlı Bakım", durus_suresi_dk=0),
            ],
        )
        assert ihlaller(sonuc, "zaman_tutarsiz") == ["IE-900001"]
        assert ihlaller(sonuc, "durus_pencere_asimi") == ["IE-900002"]
        assert ihlaller(sonuc, "acik_is_emri") == ["IE-900003"]
        assert ihlaller(sonuc, "iscilik_negatif") == ["IE-900004"]
        assert ihlaller(sonuc, "kapali_iscilik_bos") == ["IE-900005"]
        assert ihlaller(sonuc, "ariza_disi_kod_dolu") == ["IE-900006"]
        assert sonuc.karantina == []
        assert sonuc.isaretli_kayit_sayisi() == 6

    def test_karantinadaki_kayit_isaretlenmez(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie(ekipman_id="EKP-0999", ariza_kodu=None)])
        assert ihlaller(sonuc, "ekipman_referansi") == ["IE-900001"]
        assert ihlaller(sonuc, "ariza_kodu_bos") == []

    def kodsuz_parti(self, tmp_path):
        return parti_klasoru(
            tmp_path / "parti",
            [ie(is_emri_id=f"IE-90000{i}", ariza_kodu=None, acilis_zamani=f"2026-07-0{i} 08:00",
                baslama_zamani=f"2026-07-0{i} 09:00", kapanis_zamani=f"2026-07-0{i} 12:00") for i in (1, 2, 3)],
        )

    def kuyruk(self, sonuc):
        return [(o.kayit_id, o.durum) for o in sonuc.onay_kuyrugu]

    def test_ariza_kodu_kuyrugu(self, tmp_path):
        referans = mini_db(tmp_path / "ref.db")
        conn = sqlite3.connect(referans)
        conn.execute(
            "CREATE TABLE ariza_kodu_tahmin "
            "(is_emri_id TEXT, tahmin_edilen_kod TEXT, guven_skoru REAL, yontem TEXT, insan_onayi INTEGER)"
        )
        conn.executemany(
            "INSERT INTO ariza_kodu_tahmin VALUES (?, ?, ?, 'llm', ?)",
            [("IE-900001", "M01", 0.6, 0), ("IE-900002", "E01", 0.99, 1)],
        )
        conn.commit()
        conn.close()
        sonuc = kontrol_et(parti(self.kodsuz_parti(tmp_path), referans), bugun=BUGUN)
        assert sonuc.tahminle_tamamlanan == 1
        assert self.kuyruk(sonuc) == [("IE-900002", "onay_bekliyor"), ("IE-900003", "tahmin_bekliyor")]

    def test_eski_dort_kolonlu_tahmin_tablosu_onaya_gider(self, tmp_path):
        referans = mini_db(tmp_path / "ref.db")
        conn = sqlite3.connect(referans)
        conn.execute("CREATE TABLE ariza_kodu_tahmin (is_emri_id TEXT, tahmin_edilen_kod TEXT, guven_skoru REAL, yontem TEXT)")
        conn.execute("INSERT INTO ariza_kodu_tahmin VALUES ('IE-900001', 'M01', 0.99, 'llm')")
        conn.commit()
        conn.close()
        sonuc = kontrol_et(parti(self.kodsuz_parti(tmp_path), referans), bugun=BUGUN)
        assert sonuc.tahminle_tamamlanan == 0
        assert self.kuyruk(sonuc)[0] == ("IE-900001", "onay_bekliyor")

    @pytest.mark.parametrize(
        "basliklar, satirlar, tamamlanan",
        [
            (["is_emri_id", "tahmin_edilen_kod", "guven_skoru", "yontem", "insan_onayi"],
             [["IE-900001", "M01", "0.9", "llm", "False"], ["IE-900002", "E01", "0.9", "llm", "True"],
              ["IE-900003", "M01", "0.9", "llm", "0"]], 2),
            (["is_emri_id", "tahmin_edilen_kod", "guven_skoru", "yontem"],
             [["IE-900001", "M01", "0.99", "llm"], ["IE-900002", "E01", "0.99", "llm"]], 0),
        ],
    )
    def test_tahmin_csv_insan_onayi(self, tmp_path, basliklar, satirlar, tamamlanan):
        tahmin_csv = tmp_path / "tahmin.csv"
        with tahmin_csv.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([basliklar, *satirlar])
        sonuc = kontrol_et(parti(self.kodsuz_parti(tmp_path), mini_db(tmp_path / "ref.db"), tahmin_csv), bugun=BUGUN)
        assert sonuc.tahminle_tamamlanan == tamamlanan
        assert len(sonuc.onay_kuyrugu) == 3 - tamamlanan


class TestKararlar:
    def kararlar(self, *satirlar):
        return [karar_olustur({"tablo": "is_emirleri", "karar_veren": "veri.sorumlusu", **s}) for s in satirlar]

    def test_elle_duzeltme_karantinadan_cikarir(self, tmp_path):
        kararlar = self.kararlar({"kayit_id": "IE-900001", "islem": "duzelt", "kolon": "durus_suresi_dk", "yeni_deger": "45"})
        sonuc = parti_kontrol(tmp_path, [ie(durus_suresi_dk=-45)], kararlar=kararlar)
        assert sonuc.karantina == []
        assert [(d.kolon, d.eski_deger, d.yeni_deger, d.kaynak) for d in sonuc.duzeltmeler] == [
            ("durus_suresi_dk", "-45", "45", "elle")
        ]

    def test_serbest_birak_ve_reddet(self, tmp_path):
        kararlar = self.kararlar(
            {"kayit_id": "IE-900001", "islem": "serbest_birak"},
            {"kayit_id": "IE-900002", "islem": "reddet"},
        )
        sonuc = parti_kontrol(
            tmp_path, [ie(ekipman_id="EKP-0999"), ie(is_emri_id="IE-900002", ekipman_id="EKP-0999")], kararlar=kararlar
        )
        assert {k.kayit_id: k.durum for k in sonuc.karantina} == {"IE-900001": "serbest", "IE-900002": "reddedildi"}
        assert [k.kayit_id for k in sonuc.dislanan()] == ["IE-900002"]
        assert sonuc.analize_giren() == 1

    @pytest.mark.parametrize(
        "satir",
        [
            {"kayit_id": "IE-1", "islem": "sil", "karar_veren": "x"},
            {"kayit_id": "IE-1", "islem": "duzelt", "kolon": "is_emri_id", "yeni_deger": "IE-2", "karar_veren": "x"},
            {"kayit_id": "IE-1", "islem": "reddet", "karar_veren": ""},
        ],
    )
    def test_gecersiz_karar(self, satir):
        with pytest.raises(KararHatasi):
            karar_olustur({"tablo": "is_emirleri", **satir})


class TestGecmisVeAlarm:
    def kos(self, tmp_path, ad, is_emirleri):
        (tmp_path / ad).mkdir()
        sonuc = parti_kontrol(tmp_path / ad, is_emirleri)
        gecmis.gecmise_yaz(sonuc, tmp_path / "gecmis.db")
        return sonuc

    def temiz(self, n):
        return [ie(is_emri_id=f"IE-9{i:05d}", acilis_zamani=f"2026-07-01 {i % 24:02d}:00",
                   baslama_zamani=f"2026-07-01 {i % 24:02d}:30", kapanis_zamani=f"2026-07-02 {i % 24:02d}:00",
                   ekipman_id="EKP-0001" if i < 24 else "EKP-0002") for i in range(n)]

    def kodsuz(self, n, bos):
        kayitlar = self.temiz(n)
        for k in kayitlar[:bos]:
            k["ariza_kodu"] = None
        return kayitlar

    def test_gecmis_yoksa_artis_alarmi_yok(self, tmp_path):
        sonuc = self.kos(tmp_path, "k1", self.kodsuz(40, 12))
        assert sonuc.alarmlar == []

    def test_belirgin_artis_alarm_verir(self, tmp_path):
        self.kos(tmp_path, "k1", self.kodsuz(40, 1))
        self.kos(tmp_path, "k2", self.kodsuz(40, 1))
        sonuc = self.kos(tmp_path, "k3", self.kodsuz(40, 12))
        alarm = next(a for a in sonuc.alarmlar if a["kural_id"] == "ariza_kodu_bos")
        assert alarm["tur"] == "artis"
        assert "(12/40)" in alarm["mesaj"] and "(2/80)" in alarm["mesaj"]

    def test_kucuk_degisim_alarm_vermez(self, tmp_path):
        self.kos(tmp_path, "k1", self.kodsuz(40, 1))
        self.kos(tmp_path, "k2", self.kodsuz(40, 1))
        sonuc = self.kos(tmp_path, "k3", self.kodsuz(40, 2))
        assert sonuc.alarmlar == []

    def test_yeni_hata_turu(self, tmp_path):
        self.kos(tmp_path, "k1", self.kodsuz(40, 1))
        ikinci = self.temiz(40)
        ikinci.append(dict(ikinci[10], is_emri_id="IE-999999"))
        ikinci[20]["ekipman_id"] = "EKP-0999"
        ikinci[21].update(durum="Açık", kapanis_zamani=None, iscilik_saat=None)
        sonuc = self.kos(tmp_path, "k2", ikinci)
        alarmlar = {a["kural_id"]: a for a in sonuc.alarmlar}
        assert set(alarmlar) == {"*"}
        assert alarmlar["*"]["tur"] == "yeni_hata_turu"
        assert "ekipman_referansi (1)" in alarmlar["*"]["mesaj"] and "mukerrer_icerik (1)" in alarmlar["*"]["mesaj"]

    def test_paydasiz_eski_gecmis_kosu_satir_sayisiyla_kullanilir(self, tmp_path):
        conn = sqlite3.connect(tmp_path / "gecmis.db")
        conn.executescript(gecmis.SEMA.replace(", payda INTEGER", ""))
        conn.execute("INSERT INTO kosu (kosu_id, zaman, is_emri_sayisi, parca_sayisi) VALUES ('eski', '2026-01-01', 80, 0)")
        conn.execute("INSERT INTO kosu_kural VALUES ('eski', 'ariza_kodu_bos', 'isaretle', 2, 0.025)")
        conn.commit()
        conn.close()
        sonuc = self.kos(tmp_path, "k1", self.kodsuz(40, 12))
        assert "(2/80)" in next(a["mesaj"] for a in sonuc.alarmlar if a["kural_id"] == "ariza_kodu_bos")

    def test_gecmis_trend_ozeti(self, tmp_path):
        self.kos(tmp_path, "k1", self.temiz(5))
        self.kos(tmp_path, "k2", self.temiz(5))
        ozet = gecmis.trend(tmp_path / "gecmis.db", ["mukerrer_icerik"])
        assert len(ozet) == 2 and all(k["is_emri_sayisi"] == 5 for k in ozet)


class TestViewKatmani:
    def analiz_db(self, tmp_path, is_emirleri, parcalar=(), kararlar=None):
        db = mini_db(tmp_path / "analiz.db", is_emirleri, parcalar)
        conn = sqlite3.connect(db)
        conn.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
        conn.commit()
        sonuc = kontrol_et(tam_veri(db), kararlar=kararlar, bugun=BUGUN)
        veritabanina_yaz(conn, sonuc)
        conn.commit()
        return conn

    def test_karantina_dislanir_duzeltme_uygulanir(self, tmp_path):
        conn = self.analiz_db(
            tmp_path,
            [ie(ekip="ELEKTRIK BAKIM"), ie(is_emri_id="IE-900002", durus_suresi_dk=-5),
             ie(is_emri_id="IE-900003", acilis_zamani="2026-07-03 08:00", baslama_zamani="2026-07-03 09:00",
                kapanis_zamani="2026-07-03 12:00")],
            [pk(), pk(kullanim_id="PK-900002", adet=0)],
        )
        satirlar = conn.execute("SELECT is_emri_id, ekip FROM v_is_emirleri ORDER BY 1").fetchall()
        assert satirlar == [("IE-900001", "Elektrik Bakım"), ("IE-900003", "Mekanik Bakım")]
        assert conn.execute("SELECT kullanim_id FROM v_parca_kullanim").fetchall() == [("PK-900001",)]
        sorunlar = dict(conn.execute("SELECT sorun, COUNT(*) FROM v_veri_kalitesi GROUP BY 1").fetchall())
        assert sorunlar == {"ekip_yazim": 1, "karantina": 1, "parca_karantina": 1}
        assert conn.execute("SELECT ekip FROM is_emirleri WHERE is_emri_id = 'IE-900001'").fetchone() == ("ELEKTRIK BAKIM",)

    def test_serbest_birakilan_kayit_analize_doner(self, tmp_path):
        kararlar = [karar_olustur({"tablo": "is_emirleri", "kayit_id": "IE-900001", "islem": "serbest_birak",
                                   "karar_veren": "veri.sorumlusu"})]
        conn = self.analiz_db(tmp_path, [ie(oncelik=4)], kararlar=kararlar)
        assert conn.execute("SELECT COUNT(*) FROM v_is_emirleri").fetchone() == (1,)

    def test_parti_kapsami_veritabanina_yazilamaz(self, tmp_path):
        sonuc = parti_kontrol(tmp_path, [ie()])
        with pytest.raises(ValueError):
            veritabanina_yaz(sqlite3.connect(":memory:"), sonuc)


@pytest.mark.skipif(not config.RAW_DB_PATH.exists(), reason="Ham veri yok")
class TestMevcutVeri:
    @pytest.fixture(scope="class")
    @classmethod
    def sonuc(cls):
        alan = tam_veri(config.RAW_DB_PATH, config.ROOT / "outputs" / "ariza_kodu_tahminleri.csv")
        try:
            return kontrol_et(alan, bugun=BUGUN)
        finally:
            alan.kapat()

    def test_bilinen_bulgular(self, sonuc):
        sayilar = {s.kural.id: s.ihlal for s in sonuc.kural_sonuclari if s.ihlal}
        assert sayilar == {
            "ekip_yazimi": 30,
            "mukerrer_icerik": 15,
            "zaman_tutarsiz": 15,
            "durus_pencere_asimi": 33,
            "ariza_kodu_bos": 25,
            "acik_is_emri": 47,
        }

    def test_analize_giren_4800(self, sonuc):
        assert sonuc.analize_giren() == 4800
        assert sonuc.dislanan("parca_kullanim") == []

    def test_mukerrerler_view_mantigiyla_ayni(self, sonuc, tmp_path):
        kopya = tmp_path / "ham.db"
        kopya.write_bytes(config.RAW_DB_PATH.read_bytes())
        conn = sqlite3.connect(kopya)
        conn.executescript(VIEWS_SQL.read_text(encoding="utf-8"))
        view = {r[0] for r in conn.execute("SELECT mukerrer_is_emri_id FROM v_mukerrer_is_emirleri")}
        conn.close()
        assert {k.kayit_id for k in sonuc.dislanan()} == view


def test_gecmise_mutlak_yol_yazilmaz():
    from bakim.veri_kalitesi.gecmis import goreli_kaynak

    assert goreli_kaynak(str(config.ROOT / "data" / "processed" / "x.tmp")) == "data/processed/x.tmp"
    assert goreli_kaynak("/home/kullanici/gizli/parti") == "parti"
    assert goreli_kaynak("data/incoming/2026-07") == "data/incoming/2026-07"
