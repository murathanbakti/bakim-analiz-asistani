-- Analiz katmanı: agent ve raporlar yalnızca bu view'ları ve referans tabloları sorgular.
-- Ham tablolar (is_emirleri, ekipman, parca_kullanim) değiştirilmez.

DROP TABLE IF EXISTS meta;
CREATE TABLE meta (anahtar TEXT PRIMARY KEY, deger TEXT, aciklama TEXT);
INSERT INTO meta VALUES
  ('veri_baslangic', '2025-01-01', 'Verinin kapsadığı ilk gün'),
  ('veri_bitis', '2026-06-30', 'Verinin kapsadığı son gün'),
  ('referans_tarihi', '2026-06-30', '"Şu an", "son dönem", "önümüzdeki çeyrek" gibi ifadeler bu tarihe göre yorumlanır'),
  ('sonraki_ceyrek', '2026-Q3', 'Referans tarihinden sonraki çeyrek'),
  ('fiyat_varsayimi', 'guncel', 'Parça maliyetleri malzemeler tablosundaki güncel birim fiyatla hesaplanır; tarihsel fiyat yoktur');

CREATE TABLE IF NOT EXISTS ariza_kodu_tahmin (
  is_emri_id TEXT PRIMARY KEY,
  tahmin_edilen_kod TEXT,
  guven_skoru REAL,
  yontem TEXT
);

DROP VIEW IF EXISTS v_mukerrer_is_emirleri;
CREATE VIEW v_mukerrer_is_emirleri AS
SELECT b.is_emri_id AS mukerrer_is_emri_id, a.is_emri_id AS orijinal_is_emri_id
FROM is_emirleri a
JOIN is_emirleri b
  ON a.ekipman_id = b.ekipman_id
 AND a.acilis_zamani = b.acilis_zamani
 AND a.is_emri_tipi = b.is_emri_tipi
 AND COALESCE(a.ariza_kodu, '') = COALESCE(b.ariza_kodu, '')
 AND a.durus_suresi_dk = b.durus_suresi_dk
 AND a.is_emri_id < b.is_emri_id;

DROP VIEW IF EXISTS v_ekipman;
CREATE VIEW v_ekipman AS
SELECT
  e.*,
  ROUND((julianday('2026-06-30') - julianday(e.devreye_alma_tarihi)) / 365.25, 1) AS yas_yil
FROM ekipman e;

DROP VIEW IF EXISTS v_is_emirleri;
CREATE VIEW v_is_emirleri AS
WITH base AS (
  SELECT
    i.*,
    CASE i.ekip
      WHEN 'MEKANIK BAKIM' THEN 'Mekanik Bakım'
      WHEN 'ELEKTRIK BAKIM' THEN 'Elektrik Bakım'
      WHEN 'OTOMASYON' THEN 'Otomasyon'
      ELSE i.ekip
    END AS ekip_norm,
    (i.kapanis_zamani IS NOT NULL AND i.kapanis_zamani < i.baslama_zamani) AS zaman_tutarsiz,
    ROUND((julianday(i.baslama_zamani) - julianday(i.acilis_zamani)) * 1440) AS bekleme_dk,
    ROUND((julianday(i.kapanis_zamani) - julianday(i.baslama_zamani)) * 1440) AS onarim_dk,
    ROUND((julianday(i.kapanis_zamani) - julianday(i.acilis_zamani)) * 1440) AS cozum_dk
  FROM is_emirleri i
  WHERE i.is_emri_id NOT IN (SELECT mukerrer_is_emri_id FROM v_mukerrer_is_emirleri)
)
SELECT
  b.is_emri_id,
  b.ekipman_id,
  e.ekipman_adi,
  e.tesis,
  e.hat,
  e.ekipman_tipi,
  e.kritiklik,
  b.is_emri_tipi,
  b.ariza_kodu,
  ak.ariza_kategorisi,
  ak.aciklama AS ariza_kodu_aciklama,
  COALESCE(b.ariza_kodu, t.tahmin_edilen_kod) AS ariza_kodu_tamamlanmis,
  COALESCE(ak.ariza_kategorisi, akt.ariza_kategorisi) AS ariza_kategorisi_tamamlanmis,
  CASE
    WHEN b.ariza_kodu IS NOT NULL THEN 'orijinal'
    WHEN t.tahmin_edilen_kod IS NOT NULL THEN 'tahmin'
  END AS ariza_kodu_kaynagi,
  t.guven_skoru AS ariza_kodu_guven_skoru,
  b.oncelik,
  b.acilis_zamani,
  b.baslama_zamani,
  b.kapanis_zamani,
  CAST(strftime('%Y', b.acilis_zamani) AS INTEGER) AS yil,
  strftime('%Y', b.acilis_zamani) || '-Q' || ((CAST(strftime('%m', b.acilis_zamani) AS INTEGER) + 2) / 3) AS ceyrek,
  strftime('%Y-%m', b.acilis_zamani) AS ay,
  b.durus_suresi_dk,
  b.iscilik_saat,
  b.ekip_norm AS ekip,
  b.durum,
  b.aciklama,
  b.zaman_tutarsiz,
  (b.kapanis_zamani IS NOT NULL AND b.durus_suresi_dk > b.cozum_dk + 1) AS durus_pencere_asimi,
  CASE WHEN b.zaman_tutarsiz = 0 THEN b.bekleme_dk END AS bekleme_dk,
  CASE WHEN b.zaman_tutarsiz = 0 AND b.durum = 'Kapalı' THEN b.onarim_dk END AS onarim_dk,
  CASE WHEN b.zaman_tutarsiz = 0 AND b.durum = 'Kapalı' THEN b.cozum_dk END AS cozum_dk
FROM base b
JOIN ekipman e ON e.ekipman_id = b.ekipman_id
LEFT JOIN ariza_kodlari ak ON ak.ariza_kodu = b.ariza_kodu
LEFT JOIN ariza_kodu_tahmin t ON t.is_emri_id = b.is_emri_id AND b.ariza_kodu IS NULL
LEFT JOIN ariza_kodlari akt ON akt.ariza_kodu = t.tahmin_edilen_kod;

DROP VIEW IF EXISTS v_parca_kullanim;
CREATE VIEW v_parca_kullanim AS
SELECT
  p.kullanim_id,
  p.is_emri_id,
  p.malzeme_kodu,
  m.malzeme_adi,
  p.adet,
  m.birim_fiyat_tl,
  p.adet * m.birim_fiyat_tl AS tutar_tl,
  v.ekipman_id,
  v.ekipman_adi,
  v.tesis,
  v.hat,
  v.kritiklik,
  v.is_emri_tipi,
  v.ariza_kodu,
  v.acilis_zamani,
  v.yil,
  v.ceyrek,
  v.ay
FROM parca_kullanim p
JOIN malzemeler m ON m.malzeme_kodu = p.malzeme_kodu
JOIN v_is_emirleri v ON v.is_emri_id = p.is_emri_id;

DROP VIEW IF EXISTS v_veri_kalitesi;
CREATE VIEW v_veri_kalitesi AS
SELECT mukerrer_is_emri_id AS is_emri_id, 'mukerrer' AS sorun,
       'Aynı kaydın kopyası (orijinal: ' || orijinal_is_emri_id || '); analizlerden çıkarıldı' AS aciklama
FROM v_mukerrer_is_emirleri
UNION ALL
SELECT is_emri_id, 'zaman_tutarsiz',
       'Kapanış zamanı müdahale başlangıcından önce; süre metriklerinden çıkarıldı'
FROM v_is_emirleri WHERE zaman_tutarsiz = 1
UNION ALL
SELECT is_emri_id, 'durus_pencere_asimi',
       'Duruş süresi iş emrinin açık kaldığı süreden uzun; kayıt tutuldu, işaretlendi'
FROM v_is_emirleri WHERE durus_pencere_asimi = 1
UNION ALL
SELECT is_emri_id, 'ariza_kodu_eksik',
       'Arıza iş emrinde kod boş; ariza_kodu_tamamlanmis kolonunda tahmin kullanılabilir'
FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IS NULL
UNION ALL
SELECT i.is_emri_id, 'ekip_yazim',
       'Ekip adı büyük harfle girilmiş (' || i.ekip || '); normalize edildi'
FROM is_emirleri i
WHERE i.ekip IN ('MEKANIK BAKIM', 'ELEKTRIK BAKIM', 'OTOMASYON')
  AND i.is_emri_id NOT IN (SELECT mukerrer_is_emri_id FROM v_mukerrer_is_emirleri);
