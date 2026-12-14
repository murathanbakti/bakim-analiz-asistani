# Soru seti cevapları (Bölüm A ve B)

_Üretim tarihi: 2026-12-14 · Agent: `bakim.agent:answer` · Model: `gemini-3.8-flash` · k = 3 · Veritabanı parmak izi: `b973ea53da15`_

Her soru için agent'ın cevabı, çalıştırdığı SQL sorguları ve yaptığı varsayımlar; altında karşılaştırma için altın (referans) sorgu ve sonucu yer alır. Kullanılan tanımlar `docs/ARCHITECTURE.md` §5'tedir (MTTR = kapalı arızalarda ortalama açılış→kapanış süresi, referans tarihi 2026-06-30, odak skoru formülü vb.).

## A1. 2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir?

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan ekipman **Finiş Hadde Redüktör 4** (9.187 dk / 153,1 saat) olmuştur.

En fazla duruşa yol açan ilk 5 ekipman:
1. **Finiş Hadde Redüktör 4** (EKP-0054, Finiş Hadde): 49 arıza, **9.187 dk** (153,1 saat)
2. **Kaba Hadde Pompa 7** (EKP-0046, Kaba Hadde): 36 arıza, **7.856 dk** (130,9 saat)
3. **Finiş Hadde Rulo 2** (EKP-0052, Finiş Hadde): 27 arıza, **7.473 dk** (124,5 saat)
4. **Tav Fırını Motor 8** (EKP-0038, Tav Fırını): 39 arıza, **6.824 dk** (113,7 saat)
5. **Finiş Hadde Valf 5** (EKP-0055, Finiş Hadde): 39 arıza, **6.068 dk** (101,1 saat)

İlk 5 ekipmanın 3'ü Finiş Hadde hattında yer almaktadır.

**Tablo — 2025 Yılı Sıcak Haddehane En Çok Duruşa Yol Açan 5 Ekipman**

| ekipman_id | ekipman_adi | hat | ariza_sayisi | toplam_durus_dk | toplam_durus_saat |
|---|---|---|---|---|---|
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | 49 | 9.187 | 153,1 |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | 36 | 7.856 | 130,9 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | 27 | 7.473 | 124,5 |
| EKP-0038 | Tav Fırını Motor 8 | Tav Fırını | 39 | 6.824 | 113,7 |
| EKP-0055 | Finiş Hadde Valf 5 | Finiş Hadde | 39 | 6.068 | 101,1 |

### Varsayımlar

- Duruş süresi olarak arıza iş emirlerindeki durus_suresi_dk toplamı alınmıştır (planlı ve kestirimci bakımlarda duruş süresi 0 dakikadır).
- Saat değerleri duruş dakikasının 60'a bölünmesiyle (yuvarlanmış) hesaplanmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — 2025 yılında Sıcak Haddehane'de en fazla duruşa yol açan 5 ekipmanı bulmak

```sql
SELECT 
    ekipman_id,
    ekipman_adi,
    hat,
    COUNT(*) AS ariza_sayisi,
    SUM(durus_suresi_dk) AS toplam_durus_dk,
    ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat
FROM v_is_emirleri
WHERE tesis = 'Sıcak Haddehane' AND yil = 2025 AND is_emri_tipi = 'Arıza'
GROUP BY ekipman_id, ekipman_adi, hat
ORDER BY toplam_durus_dk DESC
LIMIT 5
```

**Sorgu 2** — Sıcak Haddehane 2025'te arıza dışı iş emirlerinde duruş var mı kontrolü

```sql
SELECT * FROM (
SELECT is_emri_tipi, SUM(durus_suresi_dk) AS toplam_durus_dk
FROM v_is_emirleri
WHERE tesis = 'Sıcak Haddehane' AND yil = 2025
GROUP BY is_emri_tipi
) LIMIT 500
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

A kritiklik seviyesindeki pompaların ortalama onarım süresi (MTTR) **8,83 saat** (529,5 dk) olarak gerçekleşmiştir.

Sürelerin bileşenleri ve ekipman detayları şu şekildedir:
- **Analiz Edilen Arıza Sayısı:** 139 adet kapalı arıza kaydı
- **Ortalama Bekleme Süresi:** 4,63 saat (277,8 dk) – arıza açılışından müdahaleye kadar geçen süre
- **Ortalama Fiili Onarım Süresi:** 4,20 saat (251,7 dk) – müdahale başlangıcından kapanışa kadar geçen süre

**Ekipman Bazında Dağılım:**
- **Kaba Hadde Pompa 7 (Kaba Hadde):** 55 arıza | MTTR: 9,77 saat (Bekleme: 5,11 saat, Onarım: 4,65 saat)
- **EAF Pompa 6 (EAF):** 34 arıza | MTTR: 8,43 saat (Bekleme: 4,55 saat, Onarım: 3,88 saat)
- **Tav Fırını Pompa 2 (Tav Fırını):** 50 arıza | MTTR: 8,06 saat (Bekleme: 4,15 saat, Onarım: 3,91 saat)

**Tablo — A Kritiklik Pompaların Ekipman Bazında MTTR Dağılımı**

| ekipman_adi | hat | kayit_sayisi | mttr_saat | ort_bekleme_saat | ort_onarim_saat |
|---|---|---|---|---|---|
| Kaba Hadde Pompa 7 | Kaba Hadde | 55 | 9,77 | 5,11 | 4,65 |
| EAF Pompa 6 | EAF | 34 | 8,43 | 4,55 | 3,88 |
| Tav Fırını Pompa 2 | Tav Fırını | 50 | 8,06 | 4,15 | 3,91 |

### Varsayımlar

- MTTR (ortalama çözüm süresi), kapalı ve tutarlı arıza iş emirlerinin açılışından kapanışına kadar geçen toplam süre (cozum_dk) üzerinden hesaplanmıştır.
- Bekleme süresi iş emri açılışından müdahale başlangıcına (bekleme_dk), onarım süresi ise müdahaleden kapanışa (onarim_dk) kadar olan süredir.
- Analiz dönemi 2025-01-01 ile 2026-06-30 arasındaki 18 aylık veriyi kapsamaktadır.

### Kullanılan SQL'ler

**Sorgu 1** — A kritiklikteki pompaların MTTR, ortalama bekleme ve onarım sürelerini hesaplama

```sql
SELECT * FROM (
SELECT 
    COUNT(cozum_dk) AS kayit_sayisi,
    ROUND(AVG(cozum_dk) / 60.0, 2) AS mttr_saat,
    ROUND(AVG(bekleme_dk) / 60.0, 2) AS ort_bekleme_saat,
    ROUND(AVG(onarim_dk) / 60.0, 2) AS ort_onarim_saat,
    ROUND(AVG(cozum_dk), 1) AS mttr_dk,
    ROUND(AVG(bekleme_dk), 1) AS ort_bekleme_dk,
    ROUND(AVG(onarim_dk), 1) AS ort_onarim_dk
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' 
  AND durum = 'Kapalı'
  AND ekipman_tipi = 'Pompa'
  AND kritiklik = 'A'
) LIMIT 500
```

**Sorgu 2** — A kritiklikteki pompaların ekipman bazında MTTR ve arıza sayısı dağılımı

```sql
SELECT * FROM (
SELECT 
    ekipman_adi,
    hat,
    COUNT(cozum_dk) AS kayit_sayisi,
    ROUND(AVG(cozum_dk) / 60.0, 2) AS mttr_saat,
    ROUND(AVG(bekleme_dk) / 60.0, 2) AS ort_bekleme_saat,
    ROUND(AVG(onarim_dk) / 60.0, 2) AS ort_onarim_saat
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' 
  AND durum = 'Kapalı'
  AND ekipman_tipi = 'Pompa'
  AND kritiklik = 'A'
GROUP BY ekipman_adi, hat
ORDER BY mttr_saat DESC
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

2026'nın ilk çeyreğinde (2026-Q1) yedek parça maliyeti en yüksek 5 ekipman şunlardır:

1. **Sarıcı Motor 3** (EKP-0064, Sıcak Haddehane / Sarıcı): Toplam **997.600 TL** (38 adet parça; ağırlıklı olarak Sürücü kartı ve Motor sargı onarım kiti)
2. **Finiş Hadde Rulo 2** (EKP-0052, Sıcak Haddehane / Finiş Hadde): Toplam **957.430 TL** (42 adet parça; ağırlıklı olarak Dişli seti ve Rulman)
3. **Kaba Hadde Pompa 7** (EKP-0046, Sıcak Haddehane / Kaba Hadde): Toplam **709.700 TL** (30 adet parça; ağırlıklı olarak Motor sargı onarım kiti ve Rulman)
4. **Finiş Hadde Redüktör 8** (EKP-0058, Sıcak Haddehane / Finiş Hadde): Toplam **695.500 TL** (30 adet parça; ağırlıklı olarak Dişli seti ve Rulman)
5. **Tavlama Rulo 4** (EKP-0090, Soğuk Haddehane / Tavlama): Toplam **627.600 TL** (36 adet parça; ağırlıklı olarak Dişli seti ve Rulman)

Bu ekipmanlardan 4'ü Sıcak Haddehane tesisinde yer almaktadır.

**Tablo — 2026-Q1 En Yüksek Yedek Parça Maliyetine Sahip 5 Ekipman**

| ekipman_id | ekipman_adi | tesis | hat | toplam_parca_adedi | toplam_maliyet_tl |
|---|---|---|---|---|---|
| EKP-0064 | Sarıcı Motor 3 | Sıcak Haddehane | Sarıcı | 38 | 997.600 |
| EKP-0052 | Finiş Hadde Rulo 2 | Sıcak Haddehane | Finiş Hadde | 42 | 957.430 |
| EKP-0046 | Kaba Hadde Pompa 7 | Sıcak Haddehane | Kaba Hadde | 30 | 709.700 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Sıcak Haddehane | Finiş Hadde | 30 | 695.500 |
| EKP-0090 | Tavlama Rulo 4 | Soğuk Haddehane | Tavlama | 36 | 627.600 |

### Varsayımlar

- 2026'nın ilk çeyreği olarak '2026-Q1' (2026-01-01 - 2026-03-31) dönemi alınmıştır.
- Yedek parça maliyeti v_parca_kullanim görünümündeki tutar_tl (adet × güncel birim fiyat) üzerinden hesaplanmıştır; tarihsel fiyat verisi bulunmamaktadır.

### Kullanılan SQL'ler

**Sorgu 1** — 2026-Q1 döneminde yedek parça maliyeti en yüksek 5 ekipmanı ve detaylarını bulmak

```sql
SELECT 
    ekipman_id,
    ekipman_adi,
    tesis,
    hat,
    SUM(adet) AS toplam_parca_adedi,
    SUM(tutar_tl) AS toplam_maliyet_tl
FROM v_parca_kullanim
WHERE ceyrek = '2026-Q1'
GROUP BY ekipman_id, ekipman_adi, tesis, hat
ORDER BY toplam_maliyet_tl DESC
LIMIT 5
```

**Sorgu 2** — En yüksek 5 ekipmanda en çok harcama yapılan malzemeleri görmek

```sql
SELECT * FROM (
WITH top5 AS (
    SELECT ekipman_id
    FROM v_parca_kullanim
    WHERE ceyrek = '2026-Q1'
    GROUP BY ekipman_id
    ORDER BY SUM(tutar_tl) DESC
    LIMIT 5
)
SELECT 
    p.ekipman_adi,
    p.malzeme_adi,
    SUM(p.adet) AS adet,
    SUM(p.tutar_tl) AS toplam_tl
FROM v_parca_kullanim p
JOIN top5 t ON p.ekipman_id = t.ekipman_id
WHERE p.ceyrek = '2026-Q1'
GROUP BY p.ekipman_adi, p.malzeme_adi
ORDER BY p.ekipman_adi, toplam_tl DESC
) LIMIT 500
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

Şu anda açık veya beklemede olan toplam 33 arıza iş emrinin kritikliğe göre dağılımında en büyük payı %51,5 ile B kritiklik seviyesindeki ekipmanlar almaktadır.

Dağılım detayları:
- **Kritiklik B:** 17 iş emri (%51,5 pay; 11 açık, 6 beklemede)
- **Kritiklik A (en kritik):** 11 iş emri (%33,3 pay; 7 açık, 4 beklemede)
- **Kritiklik C:** 5 iş emri (%15,2 pay; 3 açık, 2 beklemede)

Genel toplamda 21 iş emri "Açık", 12 iş emri ise "Beklemede" durumundadır. Tesis bazında bakıldığında en fazla açık/bekleyen arıza iş emri 16 adet ile Sıcak Haddehane'de, en fazla A kritiklikteki açık arıza ise 4 adet ile Çelikhane'dedir.

**Tablo — Açık ve Beklemede Olan Arıza İş Emirlerinin Kritikliğe Göre Dağılımı**

| kritiklik | is_emri_sayisi | acik_sayisi | beklemede_sayisi | yuzde |
|---|---|---|---|---|
| A | 11 | 7 | 4 | 33,3 |
| B | 17 | 11 | 6 | 51,5 |
| C | 5 | 3 | 2 | 15,2 |

### Varsayımlar

- 'Açık veya beklemede' filtresi için durum IN ('Açık', 'Beklemede') koşulu kullanılmıştır.
- Yalnızca arıza iş emirleri (is_emri_tipi = 'Arıza') analiz edilmiştir.
- Referans tarihi 2026-06-30 olarak kabul edilmiştir.

### Kullanılan SQL'ler

**Sorgu 1** — Açık ve beklemedeki arıza iş emirlerinin kritikliğe göre dağılımı

```sql
SELECT * FROM (
SELECT 
    kritiklik,
    COUNT(*) AS is_emri_sayisi,
    SUM(CASE WHEN durum = 'Açık' THEN 1 ELSE 0 END) AS acik_sayisi,
    SUM(CASE WHEN durum = 'Beklemede' THEN 1 ELSE 0 END) AS beklemede_sayisi,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS yuzde
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY kritiklik
ORDER BY kritiklik
) LIMIT 500
```

**Sorgu 2** — Toplam açık ve beklemedeki arıza iş emri sayısı özeti

```sql
SELECT * FROM (
SELECT 
    COUNT(*) AS toplam_is_emri,
    SUM(CASE WHEN durum = 'Açık' THEN 1 ELSE 0 END) AS toplam_acik,
    SUM(CASE WHEN durum = 'Beklemede' THEN 1 ELSE 0 END) AS toplam_beklemede
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
) LIMIT 500
```

**Sorgu 3** — Açık ve beklemedeki arızaların kritiklik ve tesis bazında dağılımı

```sql
SELECT * FROM (
SELECT 
    tesis,
    SUM(CASE WHEN kritiklik = 'A' THEN 1 ELSE 0 END) AS kritik_a,
    SUM(CASE WHEN kritiklik = 'B' THEN 1 ELSE 0 END) AS kritik_b,
    SUM(CASE WHEN kritiklik = 'C' THEN 1 ELSE 0 END) AS kritik_c,
    COUNT(*) AS toplam
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY tesis
ORDER BY toplam DESC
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

2025 yılında kaydedilen arızalarda toplam duruş süresi 305.767 dakika (5.096,1 saat) olup en yüksek duruş mekanik arızalardan kaynaklanmıştır.

Arıza kategorilerine göre duruş dağılımı (orijinal kodlara göre):
- **Mekanik:** 199.874 dk (3.331,2 saat) — Toplam duruşun %65,4'ü (1.239 arıza)
- **Elektrik:** 70.253 dk (1.170,9 saat) — Toplam duruşun %23,0'ı (535 arıza)
- **Hidrolik:** 22.264 dk (371,1 saat) — Toplam duruşun %7,3'ü (229 arıza)
- **Otomasyon:** 11.017 dk (183,6 saat) — Toplam duruşun %3,6'sı (194 arıza)
- **Belirtilmemiş (Arıza Kodu Boş):** 2.359 dk (39,3 saat) — Toplam duruşun %0,8'i (19 arıza)

*(Not: Arıza kodu girilmemiş 19 kayıt tahmin modelleriyle tamamlandığında toplam dağılım; Mekanik: 200.889 dk [%65,7], Elektrik: 71.473 dk [%23,4], Hidrolik: 22.388 dk [%7,3], Otomasyon: 11.017 dk [%3,6] olmaktadır).*

**Tablo — 2025 Yılı Arıza Kategorilerine Göre Duruş Süreleri**

| ariza_kategorisi | ariza_sayisi | toplam_durus_dk | toplam_durus_saat | durus_orani_yuzde |
|---|---|---|---|---|
| Mekanik | 1.239 | 199.874 | 3.331,2 | 65,4 |
| Elektrik | 535 | 70.253 | 1.170,9 | 23 |
| Hidrolik | 229 | 22.264 | 371,1 | 7,3 |
| Otomasyon | 194 | 11.017 | 183,6 | 3,6 |
| Belirtilmemiş | 19 | 2.359 | 39,3 | 0,8 |

### Varsayımlar

- Sadece 'Arıza' tipindeki iş emirleri analize dahil edilmiştir.
- Duruş süresi olarak hat duruş süresi (durus_suresi_dk) esas alınmış, saat değerleri dk / 60 formülüyle hesaplanmıştır.
- Kategori sınıflandırmasında orijinal arıza kodları (ariza_kategorisi) baz alınmış; kodu girilmemiş 19 arıza 'Belirtilmemiş' olarak ayrılmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — 2025 yılı arıza kategorilerine göre duruş süresi ve arıza sayısı dağılımı

```sql
SELECT * FROM (
SELECT 
    COALESCE(ariza_kategorisi, 'Belirtilmemiş') AS ariza_kategorisi,
    COUNT(*) AS ariza_sayisi,
    SUM(durus_suresi_dk) AS toplam_durus_dk,
    ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat,
    ROUND(100.0 * SUM(durus_suresi_dk) / SUM(SUM(durus_suresi_dk)) OVER (), 1) AS durus_orani_yuzde
FROM v_is_emirleri
WHERE yil = 2025 AND is_emri_tipi = 'Arıza'
GROUP BY ariza_kategorisi
ORDER BY toplam_durus_dk DESC
) LIMIT 500
```

**Sorgu 2** — 2025 yılı toplam arıza ve duruş süresi

```sql
SELECT * FROM (
SELECT 
    COUNT(*) AS toplam_ariza,
    SUM(durus_suresi_dk) AS genel_toplam_durus_dk,
    ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS genel_toplam_durus_saat
FROM v_is_emirleri
WHERE yil = 2025 AND is_emri_tipi = 'Arıza'
) LIMIT 500
```

**Sorgu 3** — 2025 yılında tamamlanmış arıza kategorilerine göre duruş dağılımı

```sql
SELECT * FROM (
SELECT 
    ariza_kategorisi_tamamlanmis,
    COUNT(*) AS ariza_sayisi,
    SUM(durus_suresi_dk) AS toplam_durus_dk,
    ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat,
    ROUND(100.0 * SUM(durus_suresi_dk) / SUM(SUM(durus_suresi_dk)) OVER (), 1) AS durus_orani_yuzde
FROM v_is_emirleri
WHERE yil = 2025 AND is_emri_tipi = 'Arıza'
GROUP BY ariza_kategorisi_tamamlanmis
ORDER BY toplam_durus_dk DESC
) LIMIT 500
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

Tesis genelinde planlı bakım iş emirlerinin toplam iş emirleri içindeki payı **%25,65** olup, tesis bazında en yüksek oran **%28,71** ile **Çelikhane**'de, en düşük oran ise **%21,89** ile **Sıcak Haddehane**'dedir.

### Tesis Bazında Dağılım ve Bulgular:
- **Çelikhane:** Toplam 944 iş emrinin 271'i planlı bakımdır (**%28,71**). Ayrıca 62 kestirimci bakım (**%6,57**) ve 611 arıza iş emri (**%64,72**) bulunmaktadır.
- **Soğuk Haddehane:** Toplam 861 iş emrinin 245'i planlı bakımdır (**%28,46**). Kestirimci bakım sayısı 41 (**%4,76**), arıza sayısı 575'tir (**%66,78**).
- **Yardımcı Tesisler:** Toplam 999 iş emrinin 278'i planlı bakımdır (**%27,83**). Kestirimci bakım sayısı 36 (**%3,60**), arıza sayısı 685'tir (**%68,57**).
- **Sıcak Haddehane:** Toplam 1996 iş emrinin 437'si planlı bakımdır (**%21,89**). Kestirimci bakım sayısı 81 (**%4,06**), arıza sayısı 1478'dir (**%74,05**). Sıcak Haddehane, arıza yoğunluğunun en yüksek olduğu tesistir.

### İşçilik Saati Bazında Planlı Bakım Payları:
- **Çelikhane:** %26,68 (1433,2 / 5372,2 saat)
- **Soğuk Haddehane:** %25,31 (1299,2 / 5133,1 saat)
- **Yardımcı Tesisler:** %24,30 (1436,7 / 5913,4 saat)
- **Sıcak Haddehane:** %18,57 (2287,0 / 12312,5 saat)

**Tablo — Tesis Bazında İş Emri Tipleri Dağılımı ve Planlı Bakım Payı**

| tesis | toplam_is_emri | planli_bakim_sayisi | planli_bakim_orani_yuzde | kestirimci_sayisi | kestirimci_orani_yuzde | ariza_sayisi | ariza_orani_yuzde |
|---|---|---|---|---|---|---|---|
| Soğuk Haddehane | 861 | 245 | 28,46 | 41 | 4,76 | 575 | 66,78 |
| Sıcak Haddehane | 1.996 | 437 | 21,89 | 81 | 4,06 | 1.478 | 74,05 |
| Yardımcı Tesisler | 999 | 278 | 27,83 | 36 | 3,6 | 685 | 68,57 |
| Çelikhane | 944 | 271 | 28,71 | 62 | 6,57 | 611 | 64,72 |
| Genel Toplam | 4.800 | 1.231 | 25,65 | 220 | 4,58 | 3.349 | 69,77 |

### Varsayımlar

- Planlı bakım payı tanım gereği iş emri sayısı bazında hesaplanmıştır: COUNT(Planlı Bakım) / COUNT(Tümü).
- Kestirimci bakım ayrı bir iş emri tipi olduğundan planlı bakıma dahil edilmemiş, ayrı bir kolon olarak sunulmuştur.
- Analiz veritabanındaki tüm dönemi (2025-01-01 – 2026-06-30) kapsamaktadır.

### Kullanılan SQL'ler

**Sorgu 1** — Tesis bazında iş emri tipleri dağılımı ve planlı bakım oranlarını hesaplama

```sql
SELECT * FROM (
SELECT 
    tesis,
    COUNT(*) AS toplam_is_emri,
    SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_bakim_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) AS kestirimci_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) / COUNT(*), 2) AS kestirimci_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) AS ariza_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) / COUNT(*), 2) AS ariza_orani_yuzde
FROM v_is_emirleri
GROUP BY tesis
ORDER BY planli_bakim_orani_yuzde DESC
) LIMIT 500
```

**Sorgu 2** — Genel toplam ve tesis bazında işçilik saati dağılımı

```sql
SELECT * FROM (
SELECT 
    COALESCE(tesis, 'Genel Toplam') AS tesis,
    COUNT(*) AS toplam_is_emri,
    SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_bakim_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) AS kestirimci_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) / COUNT(*), 2) AS kestirimci_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) AS ariza_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) / COUNT(*), 2) AS ariza_orani_yuzde
FROM v_is_emirleri
GROUP BY tesis
UNION ALL
SELECT 
    'Genel Toplam' AS tesis,
    COUNT(*) AS toplam_is_emri,
    SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_bakim_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) AS kestirimci_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN 1 ELSE 0 END) / COUNT(*), 2) AS kestirimci_orani_yuzde,
    SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) AS ariza_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 ELSE 0 END) / COUNT(*), 2) AS ariza_orani_yuzde
FROM v_is_emirleri
) LIMIT 500
```

**Sorgu 3** — Tesis bazında işçilik saati üzerinden planlı bakım payları

```sql
SELECT * FROM (
SELECT 
    tesis,
    ROUND(SUM(iscilik_saat), 1) AS toplam_iscilik_saat,
    ROUND(SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN iscilik_saat ELSE 0 END), 1) AS planli_iscilik_saat,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN iscilik_saat ELSE 0 END) / SUM(iscilik_saat), 2) AS planli_iscilik_yuzde,
    ROUND(SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN iscilik_saat ELSE 0 END), 1) AS kestirimci_iscilik_saat,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Kestirimci' THEN iscilik_saat ELSE 0 END) / SUM(iscilik_saat), 2) AS kestirimci_iscilik_yuzde,
    ROUND(SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN iscilik_saat ELSE 0 END), 1) AS ariza_iscilik_saat,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN iscilik_saat ELSE 0 END) / SUM(iscilik_saat), 2) AS ariza_iscilik_yuzde
FROM v_is_emirleri
GROUP BY tesis
ORDER BY planli_iscilik_yuzde DESC
) LIMIT 500
```

**Sorgu 4** — Yıllara göre tesis bazında planlı bakım payı değişimi

```sql
SELECT * FROM (
SELECT 
    tesis,
    yil,
    COUNT(*) AS toplam_is_emri,
    SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) AS planli_bakim_sayisi,
    ROUND(100.0 * SUM(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 ELSE 0 END) / COUNT(*), 2) AS planli_bakim_orani_yuzde
FROM v_is_emirleri
GROUP BY tesis, yil
ORDER BY tesis, yil
) LIMIT 500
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

**Eval sonucu:** geçti (k=3 denemede 3 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte (2026-Q3) odaklanılması gereken ilk 3 ekipman: **Finiş Hadde Redüktör 4**, **Finiş Hadde Redüktör 8** ve **Kaba Hadde Pompa 7**'dir.

Bu ekipmanların seçilme gerekçeleri ve detayları aşağıdadır:

1. **Finiş Hadde Redüktör 4 (Odak Skoru: 0.7707 - Kritiklik: A)**
   - **En Yüksek Duruş:** Son 12 ayda 47 arıza ile toplam **154.2 saat** (9.250 dk) duruşa yol açarak Sıcak Haddehane genelinde en fazla duruş üreten ekipman olmuştur.
   - **Kök Nedenler:** Duruşların büyük kısmı rulman hasarı (M01: 18 arıza, 54.1 saat), aşırı titreşim (M03: 14 arıza, 46.4 saat) ve dişli aşınmasından (M05: 8 arıza, 32.3 saat) kaynaklanmaktadır. 
   - **Maliyet:** 1.430.500 TL yedek parça tüketimi gerçekleşmiştir. Titreşim analizi ve rulman/dişli revizyonuna acil ihtiyaç duymaktadır.

2. **Finiş Hadde Redüktör 8 (Odak Skoru: 0.7703 - Kritiklik: B)**
   - **Kritik Kötüleşme Trendi:** Tesis içindeki en yüksek arıza artış eğilimine sahiptir (**trend: 3.41**). Duruş süresi önceki 6 ayda **24.3 saat** iken son 6 ayda **82.9 saate** fırlamıştır (son 12 ay toplamı: **107.2 saat**, 40 arıza).
   - **Kök Nedenler:** Arızaların odağında rulman hasarı (M01: 15 arıza, 37.4 saat) ve kaplin/kama arızaları (M02: 11 arıza, 33.2 saat) yer almaktadır.
   - **Bakım Eksikliği:** 2026-Q1'de hiç planlı bakım yapılmamış, arıza sayısı 2026-Q2'de 16 adede yükselmiştir. Önleyici bakım ve kaplin hizalama çalışmaları şarttır.

3. **Kaba Hadde Pompa 7 (Odak Skoru: 0.7176 - Kritiklik: A)**
   - **Yüksek Kritiklik ve Artış:** A kritiklik seviyesinde olup duruş süresi son 6 ayda **60.1 saate** çıkmıştır (önceki 6 ayda 26.6 saat, **trend: 2.27**; son 12 ay toplamı: **86.7 saat**, 32 arıza).
   - **Yüksek Maliyet:** 1.713.330 TL ile odak grubundaki en yüksek yedek parça maliyetine sahiptir.
   - **Kök Nedenler:** Duruşların temel sebepleri rulman hasarı (M01: 12 arıza, 36.7 saat) ve motor sargı arızasıdır (E01: 12 arıza, 31.6 saat). Pompa ve motor grubu elektriksel/mekanik kapsamlı kontrolden geçirilmelidir.

**Tablo — Sıcak Haddehane Ekipman Odak Skoru Sıralaması (İlk 5)**

| ekipman_adi | hat | kritiklik | son_12_ay_durus_saat | son_6_ay_durus_saat | onceki_6_ay_durus_saat | trend | parca_maliyeti_tl | son_12_ay_ariza_sayisi | odak_skoru |
|---|---|---|---|---|---|---|---|---|---|
| Finiş Hadde Redüktör 4 | Finiş Hadde | A | 154,2 | 79,1 | 75 | 1,05 | 1.430.500 | 47 | 0,77 |
| Finiş Hadde Redüktör 8 | Finiş Hadde | B | 107,2 | 82,9 | 24,3 | 3,41 | 1.319.940 | 40 | 0,77 |
| Kaba Hadde Pompa 7 | Kaba Hadde | A | 86,7 | 60,1 | 26,6 | 2,27 | 1.713.330 | 32 | 0,72 |
| Finiş Hadde Rulo 2 | Finiş Hadde | B | 126 | 65,7 | 60,4 | 1,09 | 1.792.720 | 31 | 0,64 |
| Sarıcı Motor 3 | Sarıcı | A | 70 | 37,3 | 32,7 | 1,14 | 1.832.270 | 29 | 0,58 |

### Varsayımlar

- Referans tarihi 2026-06-30 kabul edilmiş olup önümüzdeki çeyrek 2026-Q3 olarak alınmıştır.
- Dönemler: Son 12 ay (2025-07-01 – 2026-06-30), son 6 ay (2026-01-01 – 2026-06-30), önceki 6 ay (2025-07-01 – 2025-12-31).
- Odak skoru formülü: 0,4 × Duruş Süresi (norm) + 0,3 × Trend (norm) + 0,2 × Kritiklik Puanı (A=1.0, B=0.6, C=0.3) + 0,1 × Parça Maliyeti (norm).
- Parça maliyetleri v_parca_kullanim tablosundaki güncel birim fiyatlar üzerinden hesaplanmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — Sıcak Haddehane ekipmanları için odak skoru bileşenlerini ve skor sıralamasını hesaplama

```sql
WITH ekipman_listesi AS (
  SELECT ekipman_id, ekipman_adi, hat, kritiklik,
         CASE kritiklik WHEN 'A' THEN 1.0 WHEN 'B' THEN 0.6 WHEN 'C' THEN 0.3 ELSE 0.0 END AS kritiklik_puani
  FROM v_ekipman
  WHERE tesis = 'Sıcak Haddehane'
),
durus_verileri AS (
  SELECT 
    ekipman_id,
    SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59' THEN durus_suresi_dk ELSE 0 END) AS son_12_ay_durus_dk,
    SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani <= '2026-06-30 23:59' THEN durus_suresi_dk ELSE 0 END) AS son_6_ay_durus_dk,
    SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS onceki_6_ay_durus_dk,
    COUNT(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59' AND is_emri_tipi = 'Arıza' THEN 1 END) AS son_12_ay_ariza_sayisi
  FROM v_is_emirleri
  WHERE tesis = 'Sıcak Haddehane'
  GROUP BY ekipman_id
),
maliyet_verileri AS (
  SELECT 
    ekipman_id,
    COALESCE(SUM(tutar_tl), 0) AS son_12_ay_maliyet_tl
  FROM v_parca_kullanim
  WHERE tesis = 'Sıcak Haddehane'
    AND acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59'
  GROUP BY ekipman_id
),
birlestirilmis AS (
  SELECT 
    e.ekipman_id,
    e.ekipman_adi,
    e.hat,
    e.kritiklik,
    e.kritiklik_puani,
    COALESCE(d.son_12_ay_durus_dk, 0) AS son_12_ay_durus_dk,
    COALESCE(d.son_6_ay_durus_dk, 0) AS son_6_ay_durus_dk,
    COALESCE(d.onceki_6_ay_durus_dk, 0) AS onceki_6_ay_durus_dk,
    COALESCE(d.son_12_ay_ariza_sayisi, 0) AS son_12_ay_ariza_sayisi,
    COALESCE(m.son_12_ay_maliyet_tl, 0) AS son_12_ay_maliyet_tl,
    CASE 
      WHEN COALESCE(d.onceki_6_ay_durus_dk, 0) = 0 THEN 1.0
      ELSE 1.0 * COALESCE(d.son_6_ay_durus_dk, 0) / d.onceki_6_ay_durus_dk
    END AS ham_trend
  FROM ekipman_listesi e
  LEFT JOIN durus_verileri d ON e.ekipman_id = d.ekipman_id
  LEFT JOIN maliyet_verileri m ON e.ekipman_id = m.ekipman_id
),
max_degerler AS (
  SELECT 
    MAX(son_12_ay_durus_dk) AS max_durus,
    MAX(ham_trend) AS max_trend,
    MAX(son_12_ay_maliyet_tl) AS max_maliyet
  FROM birlestirilmis
),
skorlu AS (
  SELECT 
    b.*,
    ROUND(1.0 * b.son_12_ay_durus_dk / m.max_durus, 4) AS norm_durus,
    ROUND(1.0 * b.ham_trend / m.max_trend, 4) AS norm_trend,
    ROUND(1.0 * b.son_12_ay_maliyet_tl / m.max_maliyet, 4) AS norm_maliyet,
    ROUND(
      0.4 * (1.0 * b.son_12_ay_durus_dk / m.max_durus) +
      0.3 * (1.0 * b.ham_trend / m.max_trend) +
      0.2 * b.kritiklik_puani +
      0.1 * (1.0 * b.son_12_ay_maliyet_tl / m.max_maliyet),
      4
    ) AS odak_skoru,
    ROUND(b.son_12_ay_durus_dk / 60.0, 1) AS son_12_ay_durus_saat,
    ROUND(b.son_6_ay_durus_dk / 60.0, 1) AS son_6_ay_durus_saat,
    ROUND(b.onceki_6_ay_durus_dk / 60.0, 1) AS onceki_6_ay_durus_saat,
    ROUND(b.ham_trend, 2) AS trend_orani
  FROM birlestirilmis b
  CROSS JOIN max_degerler m
)
SELECT 
  ekipman_id,
  ekipman_adi,
  hat,
  kritiklik,
  son_12_ay_durus_dk,
  son_12_ay_durus_saat,
  son_6_ay_durus_saat,
  onceki_6_ay_durus_saat,
  trend_orani,
  son_12_ay_ariza_sayisi,
  son_12_ay_maliyet_tl,
  odak_skoru
FROM skorlu
ORDER BY odak_skoru DESC
LIMIT 10
```

**Sorgu 2** — İlk 3 ekipmanın arıza kodu dağılımı ve duruşları

```sql
SELECT * FROM (
SELECT 
  ekipman_id,
  ekipman_adi,
  ariza_kodu,
  ariza_kodu_aciklama,
  COUNT(*) AS ariza_sayisi,
  SUM(durus_suresi_dk) AS toplam_durus_dk,
  ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat
FROM v_is_emirleri
WHERE ekipman_id IN ('EKP-0054', 'EKP-0058', 'EKP-0046')
  AND is_emri_tipi = 'Arıza'
  AND acilis_zamani >= '2025-07-01'
GROUP BY ekipman_id, ekipman_adi, ariza_kodu, ariza_kodu_aciklama
ORDER BY ekipman_id, toplam_durus_dk DESC
) LIMIT 500
```

**Sorgu 3** — İlk 3 ekipmanın çeyreklik duruş ve arıza seyri

```sql
SELECT * FROM (
SELECT 
  ekipman_id,
  ekipman_adi,
  ceyrek,
  COUNT(CASE WHEN is_emri_tipi = 'Arıza' THEN 1 END) AS ariza_sayisi,
  SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN durus_suresi_dk ELSE 0 END) AS durus_dk,
  ROUND(SUM(CASE WHEN is_emri_tipi = 'Arıza' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS durus_saat,
  COUNT(CASE WHEN is_emri_tipi = 'Planlı Bakım' THEN 1 END) AS planli_bakim_sayisi
FROM v_is_emirleri
WHERE ekipman_id IN ('EKP-0054', 'EKP-0058', 'EKP-0046')
  AND ceyrek >= '2025-Q3'
GROUP BY ekipman_id, ekipman_adi, ceyrek
ORDER BY ekipman_id, ceyrek
) LIMIT 500
```

**Sorgu 4** — Sıcak Haddehane tüm ekipmanlar için odak skoru bileşenleri tablosu (ilk 10)

```sql
WITH ekipman_listesi AS (
  SELECT ekipman_id, ekipman_adi, hat, kritiklik,
         CASE kritiklik WHEN 'A' THEN 1.0 WHEN 'B' THEN 0.6 WHEN 'C' THEN 0.3 ELSE 0.0 END AS kritiklik_puani
  FROM v_ekipman
  WHERE tesis = 'Sıcak Haddehane'
),
durus_verileri AS (
  SELECT 
    ekipman_id,
    SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59' THEN durus_suresi_dk ELSE 0 END) AS son_12_ay_durus_dk,
    SUM(CASE WHEN acilis_zamani >= '2026-01-01' AND acilis_zamani <= '2026-06-30 23:59' THEN durus_suresi_dk ELSE 0 END) AS son_6_ay_durus_dk,
    SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS onceki_6_ay_durus_dk,
    COUNT(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59' AND is_emri_tipi = 'Arıza' THEN 1 END) AS son_12_ay_ariza_sayisi
  FROM v_is_emirleri
  WHERE tesis = 'Sıcak Haddehane'
  GROUP BY ekipman_id
),
maliyet_verileri AS (
  SELECT 
    ekipman_id,
    COALESCE(SUM(tutar_tl), 0) AS son_12_ay_maliyet_tl
  FROM v_parca_kullanim
  WHERE tesis = 'Sıcak Haddehane'
    AND acilis_zamani >= '2025-07-01' AND acilis_zamani <= '2026-06-30 23:59'
  GROUP BY ekipman_id
),
birlestirilmis AS (
  SELECT 
    e.ekipman_id,
    e.ekipman_adi,
    e.hat,
    e.kritiklik,
    e.kritiklik_puani,
    COALESCE(d.son_12_ay_durus_dk, 0) AS son_12_ay_durus_dk,
    COALESCE(d.son_6_ay_durus_dk, 0) AS son_6_ay_durus_dk,
    COALESCE(d.onceki_6_ay_durus_dk, 0) AS onceki_6_ay_durus_dk,
    COALESCE(d.son_12_ay_ariza_sayisi, 0) AS son_12_ay_ariza_sayisi,
    COALESCE(m.son_12_ay_maliyet_tl, 0) AS son_12_ay_maliyet_tl,
    CASE 
      WHEN COALESCE(d.onceki_6_ay_durus_dk, 0) = 0 THEN 1.0
      ELSE 1.0 * COALESCE(d.son_6_ay_durus_dk, 0) / d.onceki_6_ay_durus_dk
    END AS ham_trend
  FROM ekipman_listesi e
  LEFT JOIN durus_verileri d ON e.ekipman_id = d.ekipman_id
  LEFT JOIN maliyet_verileri m ON e.ekipman_id = m.ekipman_id
),
max_degerler AS (
  SELECT 
    MAX(son_12_ay_durus_dk) AS max_durus,
    MAX(ham_trend) AS max_trend,
    MAX(son_12_ay_maliyet_tl) AS max_maliyet
  FROM birlestirilmis
)
SELECT 
  b.ekipman_adi,
  b.hat,
  b.kritiklik,
  ROUND(b.son_12_ay_durus_dk / 60.0, 1) AS son_12_ay_durus_saat,
  ROUND(b.son_6_ay_durus_dk / 60.0, 1) AS son_6_ay_durus_saat,
  ROUND(b.onceki_6_ay_durus_dk / 60.0, 1) AS onceki_6_ay_durus_saat,
  ROUND(b.ham_trend, 2) AS trend,
  b.son_12_ay_maliyet_tl AS parca_maliyeti_tl,
  b.son_12_ay_ariza_sayisi,
  ROUND(
    0.4 * (1.0 * b.son_12_ay_durus_dk / m.max_durus) +
    0.3 * (1.0 * b.ham_trend / m.max_trend) +
    0.2 * b.kritiklik_puani +
    0.1 * (1.0 * b.son_12_ay_maliyet_tl / m.max_maliyet),
    4
  ) AS odak_skoru
FROM birlestirilmis b
CROSS JOIN max_degerler m
ORDER BY odak_skoru DESC
LIMIT 5
```

### Altın referans

Odak skorundaki ilk 3 ekipmanı (Finiş Hadde Redüktör 4, Finiş Hadde Redüktör 8, Kaba Hadde Pompa 7) sıra şartı olmadan önerir; Gerekçede duruş süresini kullanır; Gerekçede son dönemdeki artışı / trendi kullanır; Gerekçede ekipman kritikliğini dikkate alır; Gerekçeyi altın sorgudaki duruş rakamlarıyla destekler

Referans cevap:

> Odak skoruna (son 12 ay duruş ×0,4 + son 6 ay / önceki 6 ay duruş trendi ×0,3 + kritiklik ×0,2 + son 12 ay parça maliyeti ×0,1; duruş, trend ve maliyet tesis içindeki en büyük değere bölünerek 0–1 aralığına getirildi) göre önümüzdeki çeyrekte Finiş Hadde Redüktör 4 (EKP-0054), Finiş Hadde Redüktör 8 (EKP-0058) ve Kaba Hadde Pompa 7 (EKP-0046) öne çıkıyor.
> Finiş Hadde Redüktör 4 A kritiklikte ve son 12 ayda 9250 dk ile tesisin duruş lideri; seyri yatay ama hacmi çok yüksek.
> Finiş Hadde Redüktör 8'in son 12 aydaki 6434 dk duruşunun 4976 dk'sı son 6 ayda; tesisteki en hızlı artış (trend 3,41).
> Kaba Hadde Pompa 7 A kritiklikte ve son 6 ayda duruşu 1593 dk'dan 3609 dk'ya çıktı; parça maliyeti de yüksek.
> İlk iki ekipmanın skoru neredeyse eşit (0,771 ve 0,770); dördüncü sıradaki Finiş Hadde Rulo 2 (0,640) izlemede kalmalı.

<details><summary>Altın sorgu: odak_skoru</summary>

```sql
WITH e AS (
  SELECT ekipman_id, ekipman_adi, hat, kritiklik
  FROM v_ekipman WHERE tesis = 'Sıcak Haddehane'
),
d AS (
  SELECT ekipman_id,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' THEN durus_suresi_dk ELSE 0 END) AS son12_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS son6_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS onceki6_durus_dk
  FROM v_is_emirleri
  WHERE tesis = 'Sıcak Haddehane' AND is_emri_tipi = 'Arıza'
  GROUP BY ekipman_id
),
p AS (
  SELECT ekipman_id, SUM(tutar_tl) AS son12_parca_tl
  FROM v_parca_kullanim
  WHERE tesis = 'Sıcak Haddehane' AND acilis_zamani >= '2025-07-01'
  GROUP BY ekipman_id
),
b AS (
  SELECT e.ekipman_id, e.ekipman_adi, e.hat, e.kritiklik,
         COALESCE(d.son12_durus_dk, 0) AS son12_durus_dk,
         COALESCE(d.son6_durus_dk, 0) AS son6_durus_dk,
         COALESCE(d.onceki6_durus_dk, 0) AS onceki6_durus_dk,
         COALESCE(p.son12_parca_tl, 0) AS son12_parca_tl,
         CASE WHEN COALESCE(d.onceki6_durus_dk, 0) > 0
              THEN 1.0 * d.son6_durus_dk / d.onceki6_durus_dk ELSE 1 END AS trend,
         CASE e.kritiklik WHEN 'A' THEN 1.0 WHEN 'B' THEN 0.6 ELSE 0.3 END AS kritiklik_puani
  FROM e
  LEFT JOIN d USING (ekipman_id)
  LEFT JOIN p USING (ekipman_id)
)
SELECT ekipman_id, ekipman_adi, hat, kritiklik,
       son12_durus_dk, son6_durus_dk, onceki6_durus_dk,
       ROUND(trend, 3) AS trend,
       ROUND(trend / (SELECT MAX(trend) FROM b), 3) AS trend_norm,
       son12_parca_tl,
       ROUND(0.4 * son12_durus_dk / (SELECT MAX(son12_durus_dk) FROM b)
             + 0.3 * trend / (SELECT MAX(trend) FROM b)
             + 0.2 * kritiklik_puani
             + 0.1 * son12_parca_tl / (SELECT MAX(son12_parca_tl) FROM b), 4) AS odak_skoru
FROM b
ORDER BY odak_skoru DESC, ekipman_id
LIMIT 10
```

| ekipman_id | ekipman_adi | hat | kritiklik | son12_durus_dk | son6_durus_dk | onceki6_durus_dk | trend | trend_norm | son12_parca_tl | odak_skoru |
|---|---|---|---|---|---|---|---|---|---|---|
| EKP-0054 | Finiş Hadde Redüktör 4 | Finiş Hadde | A | 9.250 | 4.747 | 4.503 | 1,05 | 0,31 | 1.430.500 | 0,77 |
| EKP-0058 | Finiş Hadde Redüktör 8 | Finiş Hadde | B | 6.434 | 4.976 | 1.458 | 3,41 | 1 | 1.319.940 | 0,77 |
| EKP-0046 | Kaba Hadde Pompa 7 | Kaba Hadde | A | 5.202 | 3.609 | 1.593 | 2,27 | 0,66 | 1.713.330 | 0,72 |
| EKP-0052 | Finiş Hadde Rulo 2 | Finiş Hadde | B | 7.563 | 3.939 | 3.624 | 1,09 | 0,32 | 1.792.720 | 0,64 |
| EKP-0064 | Sarıcı Motor 3 | Sarıcı | A | 4.198 | 2.238 | 1.960 | 1,14 | 0,34 | 1.832.270 | 0,58 |
| EKP-0033 | Tav Fırını Rulo 3 | Tav Fırını | A | 5.184 | 2.380 | 2.804 | 0,85 | 0,25 | 1.449.020 | 0,58 |
| EKP-0035 | Tav Fırını Redüktör 5 | Tav Fırını | B | 4.033 | 2.933 | 1.100 | 2,67 | 0,78 | 470.700 | 0,55 |
| EKP-0032 | Tav Fırını Pompa 2 | Tav Fırını | A | 4.912 | 2.489 | 2.423 | 1,03 | 0,3 | 941.500 | 0,55 |
| EKP-0059 | Finiş Hadde Valf 9 | Finiş Hadde | A | 6.059 | 2.649 | 3.410 | 0,78 | 0,23 | 412.870 | 0,55 |
| EKP-0038 | Tav Fırını Motor 8 | Tav Fırını | A | 5.095 | 1.905 | 3.190 | 0,6 | 0,17 | 1.454.350 | 0,55 |

</details>

## B8. Rulman kaynaklı arızalar artma eğiliminde mi? Artış varsa belirli tesis veya hatlarda mı yoğunlaşıyor, yoksa genel mi?

**Eval sonucu:** geçti (k=3 denemede 2 başarılı)

**Durum:** `cevaplandi`

### Agent cevabı

Rulman kaynaklı arızalar (M01) 2026 yılında belirgin bir artış eğilimindedir ve bu artış genel olmayıp ağırlıklı olarak Sıcak Haddehane tesisinde (özellikle Finiş Hadde ve Kaba Hadde hatlarında) yoğunlaşmaktadır.

Temel bulgular:
- Genel Trend: 2025 yılında çeyrek bazında 96 ile 107 arasında seyreden rulman arıza sayısı (2025-Q1'de 107, 2025-Q2'de 96, 2025-Q3'te 103, 2025-Q4'te 100), 2026-Q1'de 132 adede, 2026-Q2'de ise 136 adede yükselmiştir. Toplam arızalar içindeki rulman hasarı payı 2025-Q1'deki %18.3 seviyesinden 2026-Q2'de %25.0 seviyesine ulaşmıştır.
- Tesis Dağılımı: Artış tesislerin geneline yayılmamış olup Sıcak Haddehane kaynaklıdır. Sıcak Haddehane'de 2025-H1 döneminde 93 olan arıza adedi, 2026-H1 döneminde %71.0 artışla 159 adede yükselmiştir (duruş süresi de 275.3 saatten 330.0 saate çıkmıştır). Diğer tesislerde belirgin bir artış görülmemiştir (Soğuk Haddehane: 40 adetten 39 adede, Çelikhane: 36 adetten 38 adede, Yardımcı Tesisler: 34 adetten 32 adede değişmiştir).
- Hat Yoğunlaşması: Sıcak Haddehane içinde en keskin artış Finiş Hadde hattında gerçekleşmiştir. Finiş Hadde'de rulman arızaları 29 adetten 64 adede çıkarak %120.7 artış (net 35 adet artış) göstermiş, duruş süresi 91.8 saatten 150.6 saate ulaşmıştır. Kaba Hadde hattında da arızalar 27 adetten 40 adede (net 13 adet artış) çıkmış, duruş süresi 82.2 saatten 97.3 saate yükselmiştir. Sarıcı hattında da 17 adetten 28 adede yükseliş kaydedilmiştir.
- Ekipman Tipi: 2025-H1 ile 2026-H1 karşılaştırıldığında artışın en çok Motor (+18 adet fark), Redüktör (+17 adet fark) ve Rulo (+16 adet fark) ekipmanlarında gerçekleştiği görülmektedir.

**Tablo — Hat ve Tesis Bazında Rulman Arızalarının Yarıyıllık Dağılımı ve Değişimi**

| tesis | hat | h1_2025_adet | h2_2025_adet | h1_2026_adet | net_fark_adet | h1_2025_durus_saat | h1_2026_durus_saat |
|---|---|---|---|---|---|---|---|
| Sıcak Haddehane | Finiş Hadde | 29 | 34 | 64 | 35 | 91,8 | 150,6 |
| Sıcak Haddehane | Kaba Hadde | 27 | 29 | 40 | 13 | 82,2 | 97,3 |
| Sıcak Haddehane | Sarıcı | 17 | 18 | 28 | 11 | 44,4 | 26,3 |
| Sıcak Haddehane | Tav Fırını | 20 | 16 | 27 | 7 | 56,9 | 55,8 |
| Çelikhane | Sürekli Döküm | 7 | 9 | 12 | 5 | 10 | 21,6 |
| Soğuk Haddehane | Tavlama | 19 | 17 | 23 | 4 | 51,5 | 80,2 |
| Yardımcı Tesisler | Vinçler | 9 | 5 | 10 | 1 | 3,3 | 10,2 |
| Soğuk Haddehane | Asitleme | 7 | 6 | 7 | 0 | 13,2 | 8,7 |
| Çelikhane | EAF | 12 | 11 | 12 | 0 | 33,1 | 26,1 |
| Yardımcı Tesisler | Basınçlı Hava | 10 | 13 | 9 | -1 | 36,9 | 21,7 |
| Yardımcı Tesisler | Su Arıtma | 15 | 14 | 13 | -2 | 57,7 | 39,4 |
| Çelikhane | Pota Ocağı | 17 | 17 | 14 | -3 | 50,9 | 30,5 |
| Soğuk Haddehane | Tandem Hadde | 14 | 14 | 9 | -5 | 57,4 | 53 |

### Varsayımlar

- Rulman kaynaklı arızalar için 'M01 - Rulman hasarı' kodu filtrelenmiştir.
- 2026 verisi ilk 6 ayı (2026-06-30'a kadar) kapsadığından, karşılaştırmalar eşit yarıyıllık dönemler (2025-H1 ve 2026-H1) ve çeyreklik bazda yapılmıştır.

### Kullanılan SQL'ler

**Sorgu 1** — Rulman arızalarının çeyreklik trendi (sayı ve duruş süresi)

```sql
SELECT * FROM (
SELECT 
    ceyrek,
    COUNT(*) AS rulman_ariza_sayisi,
    SUM(durus_suresi_dk) AS toplam_durus_dk,
    ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat,
    ROUND(AVG(durus_suresi_dk), 1) AS ort_durus_dk
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
GROUP BY ceyrek
ORDER BY ceyrek
) LIMIT 500
```

**Sorgu 2** — Rulman arızalarının toplam arızalar içindeki çeyreklik oranı

```sql
SELECT * FROM (
SELECT 
    ceyrek,
    COUNT(*) AS toplam_ariza,
    SUM(CASE WHEN ariza_kodu = 'M01' THEN 1 ELSE 0 END) AS rulman_ariza,
    ROUND(100.0 * SUM(CASE WHEN ariza_kodu = 'M01' THEN 1 ELSE 0 END) / COUNT(*), 1) AS rulman_payi_yuzde,
    SUM(durus_suresi_dk) AS toplam_durus_dk,
    SUM(CASE WHEN ariza_kodu = 'M01' THEN durus_suresi_dk ELSE 0 END) AS rulman_durus_dk,
    ROUND(100.0 * SUM(CASE WHEN ariza_kodu = 'M01' THEN durus_suresi_dk ELSE 0 END) / SUM(durus_suresi_dk), 1) AS rulman_durus_payi_yuzde
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
GROUP BY ceyrek
ORDER BY ceyrek
) LIMIT 500
```

**Sorgu 3** — Tesis bazında rulman arızalarının yarıyıllık değişimi

```sql
SELECT * FROM (
WITH donemli AS (
    SELECT 
        tesis,
        CASE 
            WHEN ceyrek IN ('2025-Q1', '2025-Q2') THEN '2025-H1'
            WHEN ceyrek IN ('2025-Q3', '2025-Q4') THEN '2025-H2'
            WHEN ceyrek IN ('2026-Q1', '2026-Q2') THEN '2026-H1'
        END AS donem,
        durus_suresi_dk
    FROM v_is_emirleri
    WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
)
SELECT 
    tesis,
    SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS h1_2025_adet,
    SUM(CASE WHEN donem = '2025-H2' THEN 1 ELSE 0 END) AS h2_2025_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) AS h1_2026_adet,
    ROUND(100.0 * (SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) - SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END)) / SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END), 1) AS degisim_yuzde_h1_kiyas,
    ROUND(SUM(CASE WHEN donem = '2025-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2025_durus_saat,
    ROUND(SUM(CASE WHEN donem = '2025-H2' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h2_2025_durus_saat,
    ROUND(SUM(CASE WHEN donem = '2026-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2026_durus_saat
FROM donemli
GROUP BY tesis
ORDER BY h1_2026_adet DESC
) LIMIT 500
```

**Sorgu 4** — Sıcak Haddehane hatları bazında rulman arızalarının yarıyıllık değişimi

```sql
SELECT * FROM (
WITH donemli AS (
    SELECT 
        hat,
        CASE 
            WHEN ceyrek IN ('2025-Q1', '2025-Q2') THEN '2025-H1'
            WHEN ceyrek IN ('2025-Q3', '2025-Q4') THEN '2025-H2'
            WHEN ceyrek IN ('2026-Q1', '2026-Q2') THEN '2026-H1'
        END AS donem,
        durus_suresi_dk
    FROM v_is_emirleri
    WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01' AND tesis = 'Sıcak Haddehane'
)
SELECT 
    hat,
    SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS h1_2025_adet,
    SUM(CASE WHEN donem = '2025-H2' THEN 1 ELSE 0 END) AS h2_2025_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) AS h1_2026_adet,
    ROUND(100.0 * (SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) - SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END)) / SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END), 1) AS artis_yuzdesi,
    ROUND(SUM(CASE WHEN donem = '2025-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2025_durus_saat,
    ROUND(SUM(CASE WHEN donem = '2026-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2026_durus_saat
FROM donemli
GROUP BY hat
ORDER BY h1_2026_adet DESC
) LIMIT 500
```

**Sorgu 5** — Tüm hatlar bazında rulman arızalarının yarıyıllık karşılaştırması

```sql
SELECT * FROM (
WITH donemli AS (
    SELECT 
        tesis,
        hat,
        CASE 
            WHEN ceyrek IN ('2025-Q1', '2025-Q2') THEN '2025-H1'
            WHEN ceyrek IN ('2025-Q3', '2025-Q4') THEN '2025-H2'
            WHEN ceyrek IN ('2026-Q1', '2026-Q2') THEN '2026-H1'
        END AS donem,
        durus_suresi_dk
    FROM v_is_emirleri
    WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
)
SELECT 
    tesis,
    hat,
    SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS h1_2025_adet,
    SUM(CASE WHEN donem = '2025-H2' THEN 1 ELSE 0 END) AS h2_2025_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) AS h1_2026_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) - SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS net_fark_adet,
    ROUND(SUM(CASE WHEN donem = '2025-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2025_durus_saat,
    ROUND(SUM(CASE WHEN donem = '2026-H1' THEN durus_suresi_dk ELSE 0 END) / 60.0, 1) AS h1_2026_durus_saat
FROM donemli
GROUP BY tesis, hat
ORDER BY net_fark_adet DESC
) LIMIT 500
```

**Sorgu 6** — Sıcak Haddehane ve genelinde rulman arızalarının ekipman tipine göre dağılımı

```sql
SELECT * FROM (
WITH donemli AS (
    SELECT 
        ekipman_tipi,
        tesis,
        CASE 
            WHEN ceyrek IN ('2025-Q1', '2025-Q2') THEN '2025-H1'
            WHEN ceyrek IN ('2026-Q1', '2026-Q2') THEN '2026-H1'
        END AS donem
    FROM v_is_emirleri
    WHERE is_emri_tipi = 'Arıza' AND ariza_kodu = 'M01'
)
SELECT 
    ekipman_tipi,
    SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS h1_2025_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) AS h1_2026_adet,
    SUM(CASE WHEN donem = '2026-H1' THEN 1 ELSE 0 END) - SUM(CASE WHEN donem = '2025-H1' THEN 1 ELSE 0 END) AS fark
FROM donemli
WHERE donem IS NOT NULL
GROUP BY ekipman_tipi
ORDER BY fark DESC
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
