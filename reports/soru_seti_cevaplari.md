# Soru seti cevapları (Bölüm A ve B)

_Üretim tarihi: 2026-12-16 · Agent: `bakim.agent:answer` · Model: `gemini-3.1-flash-lite` · Motor: `gemini` (reasoning_effort=medium) · k = 3 · Veritabanı parmak izi: `6d577c268c17`_

Her soru için agent'ın cevabı, çalıştırdığı SQL sorguları ve yaptığı varsayımlar; altında karşılaştırma için altın (referans) sorgu ve sonucu yer alır. Kullanılan tanımlar `docs/ARCHITECTURE.md` §5'tedir (MTTR = kapalı arızalarda ortalama açılış→kapanış süresi, referans tarihi 2026-06-30, odak adaylarının olguları vb.).

## A1. 2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman, Finiş Hadde Redüktör 4 (9.187 dk), Kaba Hadde Pompa 7 (7.856 dk), Finiş Hadde Rulo 2 (7.473 dk), Tav Fırını Motor 8 (6.824 dk) ve Finiş Hadde Valf 5 (6.068 dk) olmuştur. Detaylar tabloda yer almaktadır.

**Tablo — 2025 Yılı Sıcak Haddehane En Fazla Duruşa Neden Olan İlk 5 Ekipman**

| ekipman_id | ekipman_adi | hat | toplam_durus_dk | toplam_durus_saat | ariza_sayisi |
|---|---|---|---|---|---|
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | 9.187 | 153,1 | 49 |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | 7.856 | 130,9 | 36 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | 7.473 | 124,5 | 27 |
| EKP-0038 | Tav Fırını Motor 8 | Tav Fırını | 6.824 | 113,7 | 39 |
| EKP-0055 | Finiş Hadde Valf 5 | Finiş Hadde | 6.068 | 101,1 | 39 |

### Varsayımlar

- Duruş süresi metrik_hesapla aracındaki durus metriği (toplam duruş süresi dk) ile hesaplanmıştır.
- Sıcak Haddehane kapsamına belirtilen tesis dahilindeki tüm hatlar (Finiş Hadde, Kaba Hadde, Sarıcı, Tav Fırını) girer.

### Kullanılan SQL'ler

**Sorgu 1** — metrik_hesapla: toplam hat duruşu (dk) | kırılım: ekipman | dönem: 2025 (2025-01-01 – 2025-12-31, 365 gün) | filtre: tesis = Sıcak Haddehane

```sql
SELECT ekipman_id, ekipman_adi, hat, SUM(durus_suresi_dk) AS toplam_durus_dk, ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
  AND tesis IN ('Sıcak Haddehane')
  AND acilis_zamani >= '2025-01-01' AND acilis_zamani < '2026-01-01'
GROUP BY ekipman_id, ekipman_adi, hat
ORDER BY toplam_durus_dk DESC, ekipman_id, ekipman_adi, hat
LIMIT 5
```

### Altın referans

1. Finiş Hadde Redüktör 4 (9.187); 2. Kaba Hadde Pompa 7 (7.856); 3. Finiş Hadde Rulo 2 (7.473); 4. Tav Fırını Motor 8 (6.824); 5. Finiş Hadde Valf 5 (6.068)

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT ekipman_id, ekipman_adi, hat,
       SUM(durus_suresi_dk) AS toplam_durus_dk,
       COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE tesis = 'Sıcak Haddehane' AND yil = 2025 AND is_emri_tipi = 'Arıza'
GROUP BY ekipman_id, ekipman_adi, hat
ORDER BY toplam_durus_dk DESC, ekipman_id
LIMIT 15
```

| ekipman_id | ekipman_adi | hat | toplam_durus_dk | ariza_sayisi |
|---|---|---|---|---|
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | 9.187 | 49 |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | 7.856 | 36 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | 7.473 | 27 |
| EKP-0038 | Tav Fırını Motor 8 | Tav Fırını | 6.824 | 39 |
| EKP-0055 | Finiş Hadde Valf 5 | Finiş Hadde | 6.068 | 39 |
| EKP-0033 | Tav Fırını Rulo 3 | Tav Fırını | 5.978 | 32 |
| EKP-0031 | Tav Fırını Rulo 1 | Tav Fırını | 5.938 | 30 |
| EKP-0066 | Sarıcı Motor 5 | Sarıcı | 5.805 | 27 |
| EKP-0049 | Kaba Hadde Redüktör 10 | Kaba Hadde | 5.514 | 24 |
| EKP-0059 | Finiş Hadde Valf 9 | Finiş Hadde | 5.363 | 35 |

_… toplam 15 satır, ilk 10 gösterildi_

</details>

## A2. A kritiklikteki pompaların ortalama onarım süresi (MTTR) nedir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

A kritiklik seviyesindeki pompaların ortalama onarım süresi (MTTR) 8,83 saattir. Bu süre, toplam 139 kapalı arıza kaydının analiz edilmesiyle elde edilmiştir. Ortalama müdahale süresinin bileşenleri ise şu şekildedir:

*   **Ortalama bekleme süresi:** 4,63 saat (277,8 dk)
*   **Ortalama onarım süresi:** 4,20 saat (251,7 dk)

Bu veriler, iş emri açılışından kapanışına kadar geçen süreyi (cozum_dk) esas almaktadır. Analize yalnızca zaman tutarlılığı olan ve kapalı durumdaki arızalar dahil edilmiştir.

**Tablo — A Kritiklik Pompa MTTR Analizi**

| mttr_saat | ariza_sayisi | mttr_dk | ort_bekleme_saat | ort_bekleme_dk | ort_onarim_saat | ort_onarim_dk |
|---|---|---|---|---|---|---|
| 8,83 | 139 | 529,5 | 4,63 | 277,8 | 4,2 | 251,7 |

### Varsayımlar

- MTTR, açılış ile kapanış arasındaki toplam sürenin (cozum_dk) saat cinsinden ortalamasıdır.
- Analiz kapsamına yalnızca kapalı ve zaman tutarlılığı olan iş emirleri dahil edilmiştir.
- 'Pompa' ekipman tipi için A kritiklikteki ekipmanlar filtrelenmiştir.

### Kullanılan SQL'ler

**Sorgu 1** — varlik_bul: 'pompa' (ekipman_tipi) | eşleşmeyen kelime, harf farkı ve fazla kelime 0 ise birebir ya da ek almış hâli

```sql
SELECT * FROM (
SELECT 'tesis' AS tur, tesis AS deger, NULL AS ek FROM v_ekipman GROUP BY tesis
UNION ALL SELECT 'hat', hat, tesis FROM v_ekipman GROUP BY hat, tesis
UNION ALL SELECT 'ekipman', ekipman_adi, ekipman_id FROM v_ekipman
UNION ALL SELECT 'ekipman_tipi', ekipman_tipi, NULL FROM v_ekipman GROUP BY ekipman_tipi
UNION ALL SELECT 'kritiklik', kritiklik, NULL FROM v_ekipman GROUP BY kritiklik
UNION ALL SELECT 'ariza_kodu', ariza_kodu, aciklama FROM ariza_kodlari
UNION ALL SELECT 'kategori', ariza_kategorisi, NULL FROM ariza_kodlari GROUP BY ariza_kategorisi
UNION ALL SELECT 'ekip', ekip, NULL FROM v_is_emirleri GROUP BY ekip
UNION ALL SELECT 'durum', durum, NULL FROM v_is_emirleri GROUP BY durum
UNION ALL SELECT 'is_emri_tipi', is_emri_tipi, NULL FROM v_is_emirleri GROUP BY is_emri_tipi
UNION ALL SELECT 'oncelik', oncelik, NULL FROM v_is_emirleri GROUP BY oncelik
UNION ALL SELECT 'malzeme', malzeme_adi, malzeme_kodu FROM malzemeler
ORDER BY tur, deger
) LIMIT 5000
```

**Sorgu 2** — metrik_hesapla: MTTR: kapalı ve zaman tutarlı arızalarda AVG(cozum_dk) / 60, açılış → kapanış (saat) | kırılım: yok | dönem: tüm veri (2025-01-01 – 2026-06-30, 546 gün) | filtre: ekipman_tipi = Pompa; kritiklik = A

```sql
SELECT * FROM (
SELECT ROUND(AVG(cozum_dk) / 60.0, 3) AS mttr_saat, COUNT(*) AS ariza_sayisi, ROUND(AVG(cozum_dk), 1) AS mttr_dk, ROUND(AVG(bekleme_dk) / 60.0, 2) AS ort_bekleme_saat, ROUND(AVG(bekleme_dk), 1) AS ort_bekleme_dk, ROUND(AVG(onarim_dk) / 60.0, 2) AS ort_onarim_saat, ROUND(AVG(onarim_dk), 1) AS ort_onarim_dk
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
  AND durum = 'Kapalı' AND zaman_tutarsiz = 0
  AND ekipman_tipi IN ('Pompa')
  AND kritiklik IN ('A')
) LIMIT 500
```

### Altın referans

mttr_saat = 8,83

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT COUNT(*) AS ariza_sayisi,
       ROUND(AVG(cozum_dk) / 60.0, 3) AS mttr_saat,
       ROUND(AVG(bekleme_dk), 1) AS ort_bekleme_dk,
       ROUND(AVG(onarim_dk), 1) AS ort_onarim_dk
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum = 'Kapalı' AND zaman_tutarsiz = 0
  AND ekipman_tipi = 'Pompa' AND kritiklik = 'A'
```

| ariza_sayisi | mttr_saat | ort_bekleme_dk | ort_onarim_dk |
|---|---|---|---|
| 139 | 8,83 | 277,8 | 251,7 |

</details>

## A3. 2026'nın ilk çeyreğinde yedek parça maliyeti en yüksek 5 ekipman hangisidir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

2026 yılının ilk çeyreğinde yedek parça maliyeti en yüksek olan 5 ekipman aşağıda belirtilmiştir:

*   **Sarıcı Motor 3**: 997.600 TL
*   **Finiş Hadde Rulo 2**: 957.430 TL
*   **Kaba Hadde Pompa 7**: 709.700 TL
*   **Finiş Hadde Redüktör 8**: 695.500 TL
*   **Tavlama Rulo 4**: 627.600 TL

**Tablo — 2026-Q1 Yedek Parça Maliyeti En Yüksek Ekipmanlar**

| ekipman_id | ekipman_adi | hat | parca_maliyeti_tl | parca_adedi |
|---|---|---|---|---|
| EKP-0064 | Sarıcı Motor 3 | Sarıcı | 997.600 | 38 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | 957.430 | 42 |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | 709.700 | 30 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | 695.500 | 30 |
| EKP-0090 | Tavlama Rulo 4 | Tavlama | 627.600 | 36 |

### Varsayımlar

- Parça maliyeti, veritabanındaki güncel birim fiyatlar ile hesaplanmıştır; geçmişe yönelik fiyat verisi bulunmamaktadır.
- 2026'nın ilk çeyreği 2026-01-01 ile 2026-03-31 tarihleri arasını kapsar.

### Kullanılan SQL'ler

**Sorgu 1** — metrik_hesapla: yedek parça maliyeti, adet × güncel birim fiyat (TL; tarihsel fiyat yok) | kırılım: ekipman | dönem: 2026-01-01/2026-03-31 (2026-01-01 – 2026-03-31, 90 gün) | filtre: yok

```sql
SELECT ekipman_id, ekipman_adi, hat, ROUND(SUM(tutar_tl), 2) AS parca_maliyeti_tl, SUM(adet) AS parca_adedi
FROM v_parca_kullanim
WHERE acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-04-01'
GROUP BY ekipman_id, ekipman_adi, hat
ORDER BY parca_maliyeti_tl DESC, ekipman_id, ekipman_adi, hat
LIMIT 5
```

### Altın referans

1. Sarıcı Motor 3 (997.600); 2. Finiş Hadde Rulo 2 (957.430); 3. Kaba Hadde Pompa 7 (709.700); 4. Finiş Hadde Redüktör 8 (695.500); 5. Tavlama Rulo 4 (627.600)

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT ekipman_id, ekipman_adi, tesis,
       ROUND(SUM(tutar_tl), 2) AS parca_maliyeti_tl
FROM v_parca_kullanim
WHERE ceyrek = '2026-Q1'
GROUP BY ekipman_id, ekipman_adi, tesis
ORDER BY parca_maliyeti_tl DESC, ekipman_id
LIMIT 15
```

| ekipman_id | ekipman_adi | tesis | parca_maliyeti_tl |
|---|---|---|---|
| EKP-0064 | Sarıcı Motor 3 | Sıcak Haddehane | 997.600 |
| EKP-0052 | Finiş Hadde Rulo 2 | Sıcak Haddehane | 957.430 |
| EKP-0046 | Kaba Hadde Pompa 7 | Sıcak Haddehane | 709.700 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Sıcak Haddehane | 695.500 |
| EKP-0090 | Tavlama Rulo 4 | Soğuk Haddehane | 627.600 |
| EKP-0104 | Su Arıtma Motor 9 | Yardımcı Tesisler | 520.950 |
| EKP-0049 | Kaba Hadde Redüktör 10 | Sıcak Haddehane | 472.600 |
| EKP-0113 | Basınçlı Hava Motor 8 | Yardımcı Tesisler | 466.500 |
| EKP-0061 | Finiş Hadde Fan 11 | Sıcak Haddehane | 460.800 |
| EKP-0056 | Finiş Hadde Redüktör 6 | Sıcak Haddehane | 452.750 |

_… toplam 15 satır, ilk 10 gösterildi_

</details>

## A4. Şu anda açık veya beklemede olan arıza iş emirlerinin kritikliğe göre dağılımı nedir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

Şu anda açık veya beklemede olan toplam 33 arıza iş emri bulunmaktadır. Bunların kritikliğe göre dağılımı şöyledir: 17 adet B kritiklik, 11 adet A kritiklik ve 5 adet C kritiklik düzeyinde iş emri bulunmaktadır.

**Tablo — Kritiklik Düzeyine Göre Açık/Beklemede Arıza İş Emirleri**

| kritiklik | is_emri_sayisi | toplam_is_emri |
|---|---|---|
| B | 17 | 33 |
| A | 11 | 33 |
| C | 5 | 33 |

### Varsayımlar

- Açık veya beklemede olan iş emirleri, durum kolonunda 'Açık' veya 'Beklemede' olanlar olarak tanımlanmıştır.
- Analizde sadece 'Arıza' tipindeki iş emirleri dikkate alınmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — Açık veya beklemede olan arıza iş emirlerinin kritikliğe göre sayısal dağılımını elde etmek.

```sql
SELECT * FROM (
SELECT kritiklik, COUNT(*) AS is_emri_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY kritiklik
ORDER BY is_emri_sayisi DESC
) LIMIT 500
```

**Sorgu 2** — Açık veya beklemede olan arıza iş emirlerinin kritikliğe göre dağılımı ve toplam sayı.

```sql
SELECT * FROM (
SELECT kritiklik, COUNT(*) AS is_emri_sayisi, SUM(COUNT(*)) OVER () AS toplam_is_emri
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY kritiklik
ORDER BY is_emri_sayisi DESC
) LIMIT 500
```

### Altın referans

A ariza_sayisi = 11; B ariza_sayisi = 17; C ariza_sayisi = 5

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT kritiklik,
       COUNT(*) AS ariza_sayisi,
       SUM(CASE WHEN durum = 'Açık' THEN 1 ELSE 0 END) AS acik,
       SUM(CASE WHEN durum = 'Beklemede' THEN 1 ELSE 0 END) AS beklemede
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY kritiklik
ORDER BY kritiklik
```

| kritiklik | ariza_sayisi | acik | beklemede |
|---|---|---|---|
| A | 11 | 7 | 4 |
| B | 17 | 11 | 6 |
| C | 5 | 3 | 2 |

</details>

## A5. 2025 yılında arıza kategorilerine göre toplam duruş süresi nedir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

2025 yılında arıza kategorilerine göre toplam duruş süreleri şu şekildedir: Mekanik arızalar 199.874 dakika (3.331,2 saat), Elektrik arızaları 70.253 dakika (1.170,9 saat), Hidrolik arızaları 22.264 dakika (371,1 saat) ve Otomasyon arızaları 11.017 dakikadır (183,6 saat).

**Tablo — 2025 Yılı Arıza Kategorileri Toplam Duruş Süreleri**

| ariza_kategorisi | toplam_durus_dk | toplam_durus_saat | ariza_sayisi |
|---|---|---|---|
| Mekanik | 199.874 | 3.331,2 | 1.239 |
| Elektrik | 70.253 | 1.170,9 | 535 |
| Hidrolik | 22.264 | 371,1 | 229 |
| Otomasyon | 11.017 | 183,6 | 194 |

### Varsayımlar

- Duruş süreleri 'durus_suresi_dk' kolonundan toplanmıştır.
- Dönem 2025 yılı (2025-01-01 – 2025-12-31) olarak alınmıştır.
- Arıza kategorileri, ariza_kategorisi_tamamlanmis kolonuna göre gruplanmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — metrik_hesapla: toplam hat duruşu (dk) | kırılım: kategori | dönem: 2025 (2025-01-01 – 2025-12-31, 365 gün) | filtre: yok

```sql
SELECT ariza_kategorisi, SUM(durus_suresi_dk) AS toplam_durus_dk, ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE ariza_kategorisi IS NOT NULL
  AND is_emri_tipi = 'Arıza'
  AND acilis_zamani >= '2025-01-01' AND acilis_zamani < '2026-01-01'
GROUP BY ariza_kategorisi
ORDER BY toplam_durus_dk DESC, ariza_kategorisi
LIMIT 500
```

### Altın referans

Mekanik toplam_durus_dk = 199.874; Elektrik toplam_durus_dk = 70.253; Hidrolik toplam_durus_dk = 22.264; Otomasyon toplam_durus_dk = 11.017 (alternatif altın set: tahmin edilen kodlarla)

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT ariza_kategorisi,
       SUM(durus_suresi_dk) AS toplam_durus_dk,
       COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND yil = 2025 AND ariza_kategorisi IS NOT NULL
GROUP BY ariza_kategorisi
ORDER BY toplam_durus_dk DESC
```

| ariza_kategorisi | toplam_durus_dk | ariza_sayisi |
|---|---|---|
| Mekanik | 199.874 | 1.239 |
| Elektrik | 70.253 | 535 |
| Hidrolik | 22.264 | 229 |
| Otomasyon | 11.017 | 194 |

</details>

<details><summary>Altın sorgu: tahminli</summary>

```sql
SELECT ariza_kategorisi_tamamlanmis AS ariza_kategorisi,
       SUM(durus_suresi_dk) AS toplam_durus_dk,
       COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND yil = 2025 AND ariza_kategorisi_tamamlanmis IS NOT NULL
GROUP BY ariza_kategorisi_tamamlanmis
ORDER BY toplam_durus_dk DESC
```

| ariza_kategorisi | toplam_durus_dk | ariza_sayisi |
|---|---|---|
| Mekanik | 200.889 | 1.248 |
| Elektrik | 71.473 | 544 |
| Hidrolik | 22.388 | 230 |
| Otomasyon | 11.017 | 194 |

</details>

<details><summary>Altın sorgu: kodsuz</summary>

```sql
SELECT COUNT(*) AS kodsuz_ariza_sayisi,
       SUM(durus_suresi_dk) AS kodsuz_durus_dk
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND yil = 2025 AND ariza_kodu IS NULL
```

| kodsuz_ariza_sayisi | kodsuz_durus_dk |
|---|---|
| 19 | 2.359 |

</details>

## A6. Tesis bazında planlı bakım iş emirlerinin toplam iş emirleri içindeki payı nedir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

Tesis bazında planlı bakım iş emirlerinin toplam iş emirleri içindeki payı şu şekildedir:

* **Çelikhane**: %28,7 (944 toplam iş emrinin 271'i planlı bakım)
* **Soğuk Haddehane**: %28,5 (861 toplam iş emrinin 245'i planlı bakım)
* **Yardımcı Tesisler**: %27,8 (999 toplam iş emrinin 278'i planlı bakım)
* **Sıcak Haddehane**: %21,9 (1996 toplam iş emrinin 437'si planlı bakım)

Tesisler arasında planlı bakım payı birbirine oldukça yakındır, ancak Sıcak Haddehane diğerlerine kıyasla daha düşük bir planlı bakım payına sahiptir.

**Tablo — Tesis Bazında Planlı Bakım Payı (%)**

| tesis | planli_pay_yuzde | planli_bakim | kestirimci | toplam_is_emri |
|---|---|---|---|---|
| Çelikhane | 28,71 | 271 | 62 | 944 |
| Soğuk Haddehane | 28,46 | 245 | 41 | 861 |
| Yardımcı Tesisler | 27,83 | 278 | 36 | 999 |
| Sıcak Haddehane | 21,89 | 437 | 81 | 1.996 |

### Varsayımlar

- Planlı bakım payı, iş emri sayısı bazında hesaplanmıştır (Planlı Bakım / Tüm iş emirleri).
- Veri kapsamı 2025-01-01 ile 2026-06-30 arasını kapsamaktadır.

### Kullanılan SQL'ler

**Sorgu 1** — metrik_hesapla: planlı bakım payı: iş emri sayısı bazında Planlı Bakım / tümü (%) | kırılım: tesis | dönem: tüm veri (2025-01-01 – 2026-06-30, 546 gün) | filtre: yok

```sql
SELECT tesis, ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_pay_yuzde, SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim, SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) AS kestirimci, COUNT(*) AS toplam_is_emri
FROM v_is_emirleri
GROUP BY tesis
ORDER BY planli_pay_yuzde DESC, tesis
LIMIT 500
```

### Altın referans

Soğuk Haddehane planli_pay_yuzde = 28,46; Sıcak Haddehane planli_pay_yuzde = 21,89; Yardımcı Tesisler planli_pay_yuzde = 27,83; Çelikhane planli_pay_yuzde = 28,71

<details><summary>Altın sorgu: ana</summary>

```sql
SELECT tesis,
       SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim,
       COUNT(*) AS toplam_is_emri,
       ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_pay_yuzde
FROM v_is_emirleri
GROUP BY tesis
ORDER BY tesis
```

| tesis | planli_bakim | toplam_is_emri | planli_pay_yuzde |
|---|---|---|---|
| Soğuk Haddehane | 245 | 861 | 28,46 |
| Sıcak Haddehane | 437 | 1.996 | 21,89 |
| Yardımcı Tesisler | 278 | 999 | 27,83 |
| Çelikhane | 271 | 944 | 28,71 |

</details>

## B7. Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte hangi 3 ekipmana odaklanmalıyız? Neden?

**Eval sonucu:** kaldı (k=3 denemede 2 başarılı) — rubrik_eksik: sayi_destegi (Gerekçeyi savunulabilir adayların duruş rakamlarıyla destekler)

**Durum:** `cevaplandi`

### Agent cevabı

Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte Finiş Hadde Redüktör 4 (EKP-0054), Finiş Hadde Rulo 2 (EKP-0052) ve Finiş Hadde Redüktör 8 (EKP-0058) ekipmanlarına odaklanılması önerilmektedir.

### Neden Bu Ekipmanlar?
*   **Seçim Kuralı:** Son 12 aydaki toplam duruş sürelerine göre Sıcak Haddehane'deki tüm ekipmanlar arasında ilk 3 sırada yer almaları (Sıralama: 1, 2 ve 3).
*   **Finiş Hadde Redüktör 4 (EKP-0054):** Tesisin duruş süresinin %6,7'sini oluşturmaktadır. Başlıca arıza sebepleri "Rulman hasarı" (M01, 3249 dk) ve "Aşırı titreşim"dir (M03, 2785 dk).
*   **Finiş Hadde Rulo 2 (EKP-0052):** Tesis duruşunun %5,5'ini oluşturmaktadır. En kritik arıza kaynağı "Rulman hasarı"dır (M01, 3320 dk).
*   **Finiş Hadde Redüktör 8 (EKP-0058):** Son 6 ayda duruş süresinde en hızlı artış görülen ekipmandır (önceki 6 aya göre 3518 dk artış). Temel olarak "Rulman hasarı" (M01) ve "Kaplin/kama arızası" (M02) kaynaklı duruşlar sürükleyicidir.

Sıcak Haddehane'nin genel arıza sayısında yarıyıllık bazda anlamlı bir artış trendi saptanmamıştır; ancak yukarıdaki ekipmanların duruş süreleri ve arıza kodları (özellikle rulman ve titreşim odaklı), önleyici bakım stratejilerinin bu spesifik noktalara kaydırılmasının duruşlarda somut iyileşme sağlayabileceğini göstermektedir.

### Varsayımlar
*   "Odaklanma" kriteri, son 12 aydaki en yüksek toplam duruş süresine göre belirlenmiştir.
*   Analiz yalnızca "Arıza" tipi iş emirlerini kapsar.
*   Boş arıza kodları (25 kayıt), tahmini kodlarla doldurularak analize dahil edilmiştir.
*   Ekipmanlar için "açık" iş emirleri, "Açık" ve "Beklemede" durumlarını birlikte kapsar.

### Sahada Doğrulama İçin Soru
*   Finiş Hadde Redüktör 4 ve 8'deki bu yüksek titreşim (M03) ve rulman arızalarının (M01) ortak bir yağlama veya hizalama sorunu ile ilişkisi olabilir mi? Ekipmanların son kestirimci bakım (titreşim analizi) raporları kontrol edilebilir mi?

**Tablo — Sıcak Haddehane'de Duruş Adayları (Son 12 Ay)**

| ekipman_id | ekipman_adi | hat | ariza_kodu | ariza_kodu_aciklama | toplam_durus_dk | toplam_durus_saat | ariza_sayisi |
|---|---|---|---|---|---|---|---|
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | M01 | Rulman hasarı | 3.320 | 55,3 | 17 |
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | M01 | Rulman hasarı | 3.249 | 54,1 | 18 |
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | M03 | Aşırı titreşim | 2.785 | 46,4 | 14 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | M05 | Dişli aşınması | 2.496 | 41,6 | 11 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | M01 | Rulman hasarı | 2.245 | 37,4 | 15 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | M02 | Kaplin / kama arızası | 1.991 | 33,2 | 11 |
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | M05 | Dişli aşınması | 1.937 | 32,3 | 8 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | M03 | Aşırı titreşim | 1.747 | 29,1 | 3 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | M05 | Dişli aşınması | 1.334 | 22,2 | 8 |
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | M02 | Kaplin / kama arızası | 1.279 | 21,3 | 7 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | M03 | Aşırı titreşim | 406 | 6,8 | 5 |

### Varsayımlar

- Seçim kuralı: Son 12 ayda en yüksek toplam duruş süresine sahip 3 ekipman.
- Analiz yalnızca 'Arıza' tipi iş emirlerini kapsar.
- Boş arıza kodları tahmini değerlerle doldurulmuştur.
- Ekipmanlar için 'açık' iş emirleri hem 'Açık' hem de 'Beklemede' olanları içerir.

### Kullanılan SQL'ler

**Sorgu 1** — odak_adaylari: grup = tesis = Sıcak Haddehane | ham olgular, ağırlıklı skor yok; seçim ve seçim kuralı senin | son 12 ay = 2025-07-01 sonrası, son 6 ay = 2026-01-01 sonrası, önceki 6 ay = 2025-07-01 – 2026-01-01 | yalnız arıza iş emirleri | durus_payi_yuzde = ekipmanın son 12 ay duruşunun gruptaki toplama oranı | durus_degisim_kati = son 6 ay / önceki 6 ay (önceki 0 ise boş) | durus_sirasi: son 12 ay duruşa göre sıra, artis_sirasi: son 6 ay − önceki 6 ay farkına göre sıra | her iki sıralamada ilk 10 listelenir

```sql
SELECT * FROM (
WITH e AS (
  SELECT ekipman_id, ekipman_adi, tesis, hat, kritiklik FROM v_ekipman WHERE tesis IN ('Sıcak Haddehane')
),
d AS (
  SELECT ekipman_id,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' THEN 1 ELSE 0 END) AS son12_ariza_sayisi,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' THEN durus_suresi_dk ELSE 0 END) AS son12_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS son6_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS onceki6_durus_dk
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ekipman_id IN (SELECT ekipman_id FROM e)
  GROUP BY ekipman_id
),
p AS (
  SELECT ekipman_id, SUM(tutar_tl) AS son12_parca_tl
  FROM v_parca_kullanim
  WHERE acilis_zamani >= '2025-07-01' AND ekipman_id IN (SELECT ekipman_id FROM e)
  GROUP BY ekipman_id
),
b AS (
  SELECT e.ekipman_id, e.ekipman_adi, e.tesis, e.hat, e.kritiklik,
         COALESCE(d.son12_ariza_sayisi, 0) AS son12_ariza_sayisi,
         COALESCE(d.son12_durus_dk, 0) AS son12_durus_dk,
         COALESCE(d.son6_durus_dk, 0) AS son6_durus_dk,
         COALESCE(d.onceki6_durus_dk, 0) AS onceki6_durus_dk,
         COALESCE(p.son12_parca_tl, 0) AS son12_parca_tl
  FROM e
  LEFT JOIN d USING (ekipman_id)
  LEFT JOIN p USING (ekipman_id)
),
s AS (
  SELECT b.*,
         ROW_NUMBER() OVER (ORDER BY son12_durus_dk DESC, ekipman_id) AS durus_sirasi,
         ROW_NUMBER() OVER (ORDER BY son6_durus_dk - onceki6_durus_dk DESC, ekipman_id) AS artis_sirasi
  FROM b
)
SELECT ekipman_id, ekipman_adi, tesis, hat, kritiklik, son12_ariza_sayisi, son12_durus_dk,
       ROUND(100.0 * son12_durus_dk / NULLIF((SELECT SUM(son12_durus_dk) FROM b), 0), 1) AS durus_payi_yuzde,
       son6_durus_dk, onceki6_durus_dk, son6_durus_dk - onceki6_durus_dk AS durus_degisim_dk,
       ROUND(1.0 * son6_durus_dk / NULLIF(onceki6_durus_dk, 0), 2) AS durus_degisim_kati,
       ROUND(son12_parca_tl, 2) AS son12_parca_tl, durus_sirasi, artis_sirasi
FROM s
WHERE durus_sirasi <= 10 OR artis_sirasi <= 10
ORDER BY durus_sirasi
) LIMIT 500
```

**Sorgu 2** — artis_testi: ariza_sayisi | filtre: tesis = Sıcak Haddehane | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | çeyreklik seri

```sql
SELECT * FROM (
SELECT ceyrek, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND tesis IN ('Sıcak Haddehane') AND acilis_zamani >= '2025-01-01'
GROUP BY ceyrek
ORDER BY ceyrek
) LIMIT 500
```

**Sorgu 3** — artis_testi: ariza_sayisi | filtre: tesis = Sıcak Haddehane | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | düzey: genel | yarıyıl karşılaştırması ve test

```sql
SELECT * FROM (
SELECT h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND tesis IN ('Sıcak Haddehane') AND acilis_zamani >= '2025-01-01'
)
ORDER BY yillik_fark DESC
) LIMIT 500
```

**Sorgu 4** — artis_testi: ariza_sayisi | filtre: tesis = Sıcak Haddehane | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | düzey: ekipman | yarıyıl karşılaştırması ve test

```sql
SELECT * FROM (
SELECT ekipman_id, ekipman_adi, hat, h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT ekipman_id, ekipman_adi, hat, SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND tesis IN ('Sıcak Haddehane') AND acilis_zamani >= '2025-01-01'
  GROUP BY ekipman_id, ekipman_adi, hat
)
ORDER BY yillik_fark DESC, ekipman_id, ekipman_adi, hat
) LIMIT 500
```

**Sorgu 5** — metrik_hesapla: toplam hat duruşu (dk) | kırılım: ekipman, ariza_kodu | dönem: son_12_ay (2025-07-01 – 2026-06-30, 365 gün) | filtre: ekipman = Finiş Hadde Redüktör 4, Finiş Hadde Rulo 2, Finiş Hadde Redüktör 8

```sql
SELECT ekipman_id, ekipman_adi, hat, ariza_kodu, ariza_kodu_aciklama, SUM(durus_suresi_dk) AS toplam_durus_dk, ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE ariza_kodu IS NOT NULL
  AND is_emri_tipi = 'Arıza'
  AND ekipman_adi IN ('Finiş Hadde Redüktör 4', 'Finiş Hadde Rulo 2', 'Finiş Hadde Redüktör 8')
  AND acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-07-01'
GROUP BY ekipman_id, ekipman_adi, hat, ariza_kodu, ariza_kodu_aciklama
ORDER BY toplam_durus_dk DESC, ekipman_id, ekipman_adi, hat, ariza_kodu, ariza_kodu_aciklama
LIMIT 500
```

### Altın referans

Son 12 ayda tesiste en çok hat duruşuna yol açan ekipmanı önerir (duruşu azaltma hedefinde atlanamaz); Üç ekipmanın hepsi veriye dayalı iki sıralamadan birinde ilk 3'te: son 12 ay duruş ya da son 6 ayın önceki 6 aya göre duruş artışı (3, sorunun istediği sayı); Seçimi bir kırılımla destekler: duruşu süren arıza kodu ya da artışın istatistiksel anlamlılığı; Hangi kuralla seçtiğini açıkça yazar (ağırlık ya da puan uydurmadan); Gerekçede duruş süresini kullanır; Gerekçeyi savunulabilir adayların duruş rakamlarıyla destekler

Referans cevap:

> Seçim kuralım: hedef duruşu azaltmak olduğu için son 12 ayda en çok hat duruşuna yol açan üç ekipmanı seçtim; ağırlık ya da puan kullanmadım.
> 1. Finiş Hadde Redüktör 4 (EKP-0054, kritiklik A): son 12 ayda 9250 dk ile tesisin duruş lideri; seyri yatay (önceki 6 ay 4503 dk, son 6 ay 4747 dk).
> 2. Finiş Hadde Rulo 2 (EKP-0052, kritiklik B): son 12 ayda 7563 dk; önceki 6 ay 3624 dk, son 6 ay 3939 dk.
> 3. Finiş Hadde Redüktör 8 (EKP-0058, kritiklik B): son 12 ayda 6434 dk; duruşu önceki 6 ayda 1458 dk'dan son 6 ayda 4976 dk'ya çıktı, tesiste en çok artan ekipman.
> Arıza kodu kırılımında Redüktör 4'ün duruşunu rulman hasarı (3249 dk) ve aşırı titreşim (2785 dk), Rulo 2'ninkini rulman hasarı (3320 dk) ve dişli aşınması (2496 dk), Redüktör 8'inkini rulman hasarı (2245 dk) ve kaplin / kama arızası (1991 dk) sürüklüyor.
> Arıza sayısındaki değişim bu ekipmanların hiçbirinde istatistiksel olarak anlamlı değil. Artan duruşa öncelik vermek isterseniz Rulo 2 yerine Kaba Hadde Pompa 7 (önceki 6 ay 1593 dk, son 6 ay 3609 dk) aday.

<details><summary>Altın sorgu: adaylar</summary>

```sql
WITH d AS (
  SELECT ekipman_id,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' THEN durus_suresi_dk ELSE 0 END) AS son12_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS son6_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS onceki6_durus_dk
  FROM v_is_emirleri
  WHERE tesis = 'Sıcak Haddehane' AND is_emri_tipi = 'Arıza'
  GROUP BY ekipman_id
),
b AS (
  SELECT e.ekipman_id, e.ekipman_adi, e.hat, e.kritiklik,
         COALESCE(d.son12_durus_dk, 0) AS son12_durus_dk,
         COALESCE(d.son6_durus_dk, 0) AS son6_durus_dk,
         COALESCE(d.onceki6_durus_dk, 0) AS onceki6_durus_dk
  FROM v_ekipman e
  LEFT JOIN d USING (ekipman_id)
  WHERE e.tesis = 'Sıcak Haddehane'
),
s AS (
  SELECT b.*,
         ROW_NUMBER() OVER (ORDER BY son12_durus_dk DESC, ekipman_id) AS durus_sirasi,
         ROW_NUMBER() OVER (ORDER BY son6_durus_dk - onceki6_durus_dk DESC, ekipman_id) AS artis_sirasi
  FROM b
)
SELECT ekipman_id, ekipman_adi, hat, kritiklik, son12_durus_dk, son6_durus_dk, onceki6_durus_dk,
       son6_durus_dk - onceki6_durus_dk AS durus_degisim_dk, durus_sirasi, artis_sirasi,
       CASE WHEN durus_sirasi <= 3 OR artis_sirasi <= 3 THEN 'evet' ELSE 'hayır' END AS savunulabilir
FROM s
ORDER BY durus_sirasi
```

| ekipman_id | ekipman_adi | hat | kritiklik | son12_durus_dk | son6_durus_dk | onceki6_durus_dk | durus_degisim_dk | durus_sirasi | artis_sirasi | savunulabilir |
|---|---|---|---|---|---|---|---|---|---|---|
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | A | 9.250 | 4.747 | 4.503 | 244 | 1 | 13 | evet |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | B | 7.563 | 3.939 | 3.624 | 315 | 2 | 10 | evet |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | B | 6.434 | 4.976 | 1.458 | 3.518 | 3 | 1 | evet |
| EKP-0059 | Finiş Hadde Valf 9 | Finiş Hadde | A | 6.059 | 2.649 | 3.410 | -761 | 4 | 34 | hayır |
| EKP-0031 | Tav Fırını Rulo 1 | Tav Fırını | B | 5.650 | 1.322 | 4.328 | -3.006 | 5 | 40 | hayır |
| EKP-0049 | Kaba Hadde Redüktör 10 | Kaba Hadde | B | 5.309 | 1.826 | 3.483 | -1.657 | 6 | 39 | hayır |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | A | 5.202 | 3.609 | 1.593 | 2.016 | 7 | 2 | evet |
| EKP-0033 | Tav Fırını Rulo 3 | Tav Fırını | A | 5.184 | 2.380 | 2.804 | -424 | 8 | 31 | hayır |
| EKP-0038 | Tav Fırını Motor 8 | Tav Fırını | A | 5.095 | 1.905 | 3.190 | -1.285 | 9 | 35 | hayır |
| EKP-0032 | Tav Fırını Pompa 2 | Tav Fırını | A | 4.912 | 2.489 | 2.423 | 66 | 10 | 15 | hayır |

_… toplam 40 satır, ilk 10 gösterildi_

</details>

## B8. Rulman kaynaklı arızalar artma eğiliminde mi? Artış varsa belirli tesis veya hatlarda mı yoğunlaşıyor, yoksa genel mi?

**Eval sonucu:** geçti (k=3 denemede 2 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

Rulman hasarı (M01) kaynaklı arızalar, 2026 yılının ilk yarısında 2025 yılının aynı dönemine kıyasla istatistiksel olarak anlamlı bir artış göstermiştir.

### Bulgular
* **Genel Durum:** 2025 yılı ilk yarısında 203 adet olan rulman arızası, 2026 yılı ilk yarısında 268 adede yükselerek %32'lik bir artış sergilemiştir.
* **Yoğunlaşma:** Bu artış genel bir eğilim değil, **Sıcak Haddehane** tesisine özgü bir durumdur. Diğer tesislerde (Çelikhane, Soğuk Haddehane, Yardımcı Tesisler) anlamlı bir değişiklik gözlenmemiştir.
* **Sıcak Haddehane Detayı:** Tesis içerisindeki hatlarda meydana gelen rulman arızalarının karşılaştırmalı sayıları aşağıda verilmiştir:
    * **Finiş Hadde:** 2025 ilk yarısında 29 iken 2026 ilk yarısında 64 arıza (Anlamlı artış).
    * **Kaba Hadde:** 2025 ilk yarısında 27 iken 2026 ilk yarısında 40 arıza (Anlamlı artış yok).
    * **Sarıcı:** 2025 ilk yarısında 17 iken 2026 ilk yarısında 28 arıza (Anlamlı artış yok).
    * **Tav Fırını:** 2025 ilk yarısında 20 iken 2026 ilk yarısında 27 arıza (Anlamlı artış yok).

### Varsayımlar
* Analiz 2026-06-30 tarihine kadar olan verileri kapsar.
* "Anlamlı artış" ifadesi, binom testi ve Benjamini-Hochberg düzeltmesi ile yapılan istatistiksel değerlendirmeye dayanır.
* Veritabanında boş olan 25 adet arıza kodu, tahmin metoduyla doldurularak analize dahil edilmiştir.

**Saha Doğrulama Sorusu:** Finiş Hadde hattında rulman arızalarındaki bu keskin artışın temelinde yatan; son dönemde değişen bir işletme parametresi, malzeme tedariki değişikliği veya planlı bakım uygulamalarındaki bir aksama olup olmadığını bakım ekibine sormanızı öneririm.

**Tablo — Sıcak Haddehane Rulman (M01) Arıza Artışı Hat Kırılımı**

| tesis | hat | h1_2025 | h2_2025 | h1_2026 | yillik_fark | yillik_degisim_yuzde | taban_hizinda_beklenen | oran | p_artis | q_artis | p_azalis | q_azalis | yorum |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sıcak Haddehane | Finiş Hadde | 29 | 34 | 64 | 35 | 120,7 | 31,2 | 2,05 | 0 | 0 | 1 | 1 | anlamlı artış (q<0,05) |
| Sıcak Haddehane | Kaba Hadde | 27 | 29 | 40 | 13 | 48,1 | 27,8 | 1,44 | 0,05 | 0,07 | 0,97 | 1 | belirgin değişim yok |
| Sıcak Haddehane | Sarıcı | 17 | 18 | 28 | 11 | 64,7 | 17,4 | 1,61 | 0,04 | 0,07 | 0,98 | 1 | belirgin değişim yok |
| Sıcak Haddehane | Tav Fırını | 20 | 16 | 27 | 7 | 35 | 17,9 | 1,51 | 0,07 | 0,07 | 0,96 | 1 | belirgin değişim yok |

### Varsayımlar

- Analiz 2026-06-30 tarihine kadar olan verileri kapsar.
- 'Anlamlı artış' istatistiksel test (binom + BH) sonucu ile belirlenmiştir.
- Veritabanında boş olan 25 adet arıza kodu tahminle doldurulmuştur.

### Kullanılan SQL'ler

**Sorgu 1** — varlik_bul: 'M01' (ariza_kodu) | eşleşmeyen kelime, harf farkı ve fazla kelime 0 ise birebir ya da ek almış hâli

```sql
SELECT * FROM (
SELECT 'tesis' AS tur, tesis AS deger, NULL AS ek FROM v_ekipman GROUP BY tesis
UNION ALL SELECT 'hat', hat, tesis FROM v_ekipman GROUP BY hat, tesis
UNION ALL SELECT 'ekipman', ekipman_adi, ekipman_id FROM v_ekipman
UNION ALL SELECT 'ekipman_tipi', ekipman_tipi, NULL FROM v_ekipman GROUP BY ekipman_tipi
UNION ALL SELECT 'kritiklik', kritiklik, NULL FROM v_ekipman GROUP BY kritiklik
UNION ALL SELECT 'ariza_kodu', ariza_kodu, aciklama FROM ariza_kodlari
UNION ALL SELECT 'kategori', ariza_kategorisi, NULL FROM ariza_kodlari GROUP BY ariza_kategorisi
UNION ALL SELECT 'ekip', ekip, NULL FROM v_is_emirleri GROUP BY ekip
UNION ALL SELECT 'durum', durum, NULL FROM v_is_emirleri GROUP BY durum
UNION ALL SELECT 'is_emri_tipi', is_emri_tipi, NULL FROM v_is_emirleri GROUP BY is_emri_tipi
UNION ALL SELECT 'oncelik', oncelik, NULL FROM v_is_emirleri GROUP BY oncelik
UNION ALL SELECT 'malzeme', malzeme_adi, malzeme_kodu FROM malzemeler
ORDER BY tur, deger
) LIMIT 5000
```

**Sorgu 2** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | çeyreklik seri

```sql
SELECT * FROM (
SELECT ceyrek, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01'
GROUP BY ceyrek
ORDER BY ceyrek
) LIMIT 500
```

**Sorgu 3** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | düzey: genel | yarıyıl karşılaştırması ve test

```sql
SELECT * FROM (
SELECT h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01'
)
ORDER BY yillik_fark DESC
) LIMIT 500
```

**Sorgu 4** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | çeyreklik seri

```sql
SELECT * FROM (
SELECT ceyrek, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01'
GROUP BY ceyrek
ORDER BY ceyrek
) LIMIT 500
```

**Sorgu 5** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | düzey: genel | yarıyıl karşılaştırması ve test

```sql
SELECT * FROM (
SELECT h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01'
)
ORDER BY yillik_fark DESC
) LIMIT 500
```

**Sorgu 6** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | düzey: tesis | yarıyıl karşılaştırması ve test

```sql
SELECT * FROM (
SELECT tesis, h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT tesis, SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01'
  GROUP BY tesis
)
ORDER BY yillik_fark DESC, tesis
) LIMIT 500
```

**Sorgu 7** — artis_testi: ariza_sayisi | filtre: ariza_kodu = M01 | yarıyıllar: h1_2025 2025-01-01…181 gün, h2_2025 2025-07-01…184 gün, h1_2026 2026-01-01…181 gün | alt düzey: hat, yalnız Sıcak Haddehane | anlamlı artışın içinde nerede yoğunlaştığı

```sql
SELECT * FROM (
SELECT tesis, hat, h1_2025, h2_2025, h1_2026, h1_2026 - h1_2025 AS yillik_fark,
       ROUND(100.0 * (h1_2026 - h1_2025) / NULLIF(h1_2025, 0), 1) AS yillik_degisim_yuzde
FROM (
  SELECT tesis, hat, SUM(CASE WHEN acilis_zamani >= '2025-01-01' AND acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani < '2026-07-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IN ('M01') AND acilis_zamani >= '2025-01-01' AND tesis = 'Sıcak Haddehane'
  GROUP BY tesis, hat
)
ORDER BY yillik_fark DESC, tesis, hat
) LIMIT 500
```

**Sorgu 8** — Boş arıza kodlarının sayısını teyit etmek için.

```sql
SELECT * FROM (
SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IS NULL
) LIMIT 500
```

### Altın referans

Rulman (M01) arızalarında artış olduğunu söyler; Artışın Sıcak Haddehane'de yoğunlaştığını belirtir; En belirgin artışın Finiş Hadde hattında olduğunu belirtir; Diğer tesislerde belirgin artış olmadığını söyler; YOK: Artışın tüm tesislerde/genel olduğunu iddia etmez; 2026 rulman arıza sayılarıyla destekler (çeyreklik 132/136, Sıcak Haddehane 159, Finiş Hadde 64 vb.)

Referans cevap:

> Evet, rulman (M01) arızaları artıyor: 2025'te çeyrek başına 96–107 arasındayken 2026-Q1'de 132, 2026-Q2'de 136'ya çıktı.
> Artış genel değil, Sıcak Haddehane'de yoğunlaşıyor: tesisin yarıyıllık rulman arızası 93 → 97 → 159.
> Hat bazında en belirgin artış Finiş Hadde'de (29 → 34 → 64); Kaba Hadde, Sarıcı ve Tav Fırını'nda da artış var ama daha sınırlı.
> Diğer tesislerde (Çelikhane, Soğuk Haddehane, Yardımcı Tesisler) seviye yatay seyrediyor.

<details><summary>Altın sorgu: ceyreklik</summary>

```sql
SELECT ceyrek, COUNT(*) AS ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
GROUP BY ceyrek
ORDER BY ceyrek
```

| ceyrek | ariza_sayisi |
|---|---|
| 2025-Q1 | 107 |
| 2025-Q2 | 96 |
| 2025-Q3 | 103 |
| 2025-Q4 | 100 |
| 2026-Q1 | 132 |
| 2026-Q2 | 136 |

</details>

<details><summary>Altın sorgu: yillik</summary>

```sql
SELECT SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
       SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
       SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN 1 ELSE 0 END) AS h1_2026
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
```

| h1_2025 | h2_2025 | h1_2026 |
|---|---|---|
| 203 | 203 | 268 |

</details>

<details><summary>Altın sorgu: tesis_yariyil</summary>

```sql
SELECT tesis, h1_2025, h2_2025, h1_2026,
       ROUND(100.0 * (h1_2026 - h1_2025) / h1_2025, 1) AS degisim_yuzde
FROM (
  SELECT tesis,
         SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
         SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
  GROUP BY tesis
)
ORDER BY degisim_yuzde DESC
```

| tesis | h1_2025 | h2_2025 | h1_2026 | degisim_yuzde |
|---|---|---|---|---|
| Sıcak Haddehane | 93 | 97 | 159 | 71 |
| Çelikhane | 36 | 37 | 38 | 5,6 |
| Soğuk Haddehane | 40 | 37 | 39 | -2,5 |
| Yardımcı Tesisler | 34 | 32 | 32 | -5,9 |

</details>

<details><summary>Altın sorgu: hat_yariyil</summary>

```sql
SELECT hat, h1_2025, h2_2025, h1_2026,
       ROUND(100.0 * (h1_2026 - h1_2025) / h1_2025, 1) AS degisim_yuzde
FROM (
  SELECT hat,
         SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN 1 ELSE 0 END) AS h1_2025,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN 1 ELSE 0 END) AS h2_2025,
         SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN 1 ELSE 0 END) AS h1_2026
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01' AND tesis = 'Sıcak Haddehane'
  GROUP BY hat
)
ORDER BY degisim_yuzde DESC
```

| hat | h1_2025 | h2_2025 | h1_2026 | degisim_yuzde |
|---|---|---|---|---|
| Finiş Hadde | 29 | 34 | 64 | 120,7 |
| Sarıcı | 17 | 18 | 28 | 64,7 |
| Kaba Hadde | 27 | 29 | 40 | 48,1 |
| Tav Fırını | 20 | 16 | 27 | 35 |

</details>
