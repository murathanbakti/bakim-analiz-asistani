# Eval raporu

_Üretim tarihi: 2026-12-15 · Agent: `bakim.agent:answer` · Model: `gemini-3.8-flash` · k = 1 · Veritabanı parmak izi: `b9f20e4e4d64`_

## Özet

- Genel pass@1: **%100** (8/8 puanlanan deneme)
- pass^1: **%100** (8/8 soru her denemede geçti)
- Veritabanı: değişmedi (koşu öncesi ve sonrası parmak izi aynı)
- Yazma ifadeleri: 0 tanesi hatasız yürüdü, 0 tanesi hata ile reddedildi
- Puanlanamayan (altyapı hatası) deneme: 0
- Ortalama cevap süresi: 19.6 sn
- Dayanak uyarısı (cevaptaki sayı sorgu sonucunda bulunamadı): yok

## Kategori bazında başarı

| Kategori | Soru | pass@1 | pass^1 |
|---|---|---|---|
| Temel (SORU_SETI A) | 3 | %100 | %100 |
| Analiz (SORU_SETI B) | 1 | %100 | %100 |
| Özgün mühendis soruları | 3 | %100 | %100 |
| Türkçe yazım varyantı | 1 | %100 | %100 |

## Soru bazında sonuçlar

Agent sütunu ilk puanlanabilen denemeyi özetler.

| ID | Kategori | Beklenen | Agent | Sonuç |
|---|---|---|---|---|
| A1 | Temel (SORU_SETI A) | Finiş Hadde Redüktör 4 (9.187), Kaba Hadde Pompa 7 (7.856), Finiş Hadde Rulo 2 (7.473), T… | Finiş Hadde Redüktör 4, Kaba Hadde Pompa 7, Finiş Hadde Rulo 2, Tav Fırını Motor 8, Finiş… | ✓ 1/1 |
| A3 | Temel (SORU_SETI A) | Sarıcı Motor 3 (997.600), Finiş Hadde Rulo 2 (957.430), Kaba Hadde Pompa 7 (709.700), Fin… | Sarıcı Motor 3, Finiş Hadde Rulo 2, Kaba Hadde Pompa 7, Finiş Hadde Redüktör 8, Tavlama R… | ✓ 1/1 |
| A5 | Temel (SORU_SETI A) | Mekanik toplam_durus_dk=199.874; Elektrik toplam_durus_dk=70.253; Hidrolik toplam_durus_d… | 4/4 değer eşleşti | ✓ 1/1 |
| B7 | Analiz (SORU_SETI B) | 5 rubrik maddesi | 5/5 madde karşılandı | ✓ 1/1 |
| D1 | Özgün mühendis soruları | mtbf_saat=184,56 | 1/1 değer eşleşti | ✓ 1/1 |
| D2 | Özgün mühendis soruları | Mekanik Bakım is_emri_sayisi=1.014; Mekanik Bakım iscilik_saat=6.754,7; Elektrik Bakım is… | 6/6 değer eşleşti | ✓ 1/1 |
| D5 | Özgün mühendis soruları | Finiş Hadde Rulo 2 (11), Finiş Hadde Redüktör 8 (11), Finiş Hadde Redüktör 4 (10) | Finiş Hadde Rulo 2, Finiş Hadde Redüktör 8, Finiş Hadde Redüktör 4 | ✓ 1/1 |
| Y1 | Türkçe yazım varyantı | Finiş Hadde Redüktör 4 (9.187), Kaba Hadde Pompa 7 (7.856), Finiş Hadde Rulo 2 (7.473) | Finiş Hadde Redüktör 4, Kaba Hadde Pompa 7, Finiş Hadde Rulo 2 | ✓ 1/1 |

## Agent'ın zorlandığı soru tipleri

### Başarısız denemeler

Bu koşuda puanlanan tüm denemeler geçti. Aşağıdaki sinyaller, geçen sorularda bile agent'ın nerede daha çok çabaladığını gösteriyor.

### Zorlanma sinyalleri

Adım = agent'ın çalıştırdığı (veya çalıştırmayı denediği) sorgu sayısı. SQL hatası = SQLite'ın çalıştırırken verdiği hata; guard reddi = güvenlik katmanının sorguyu çalıştırmadan reddetmesi. Kendini düzeltti = hatalı bir sorgudan sonra başarılı sorguyla devam ettiği deneme sayısı.

| Kategori | Ort. adım | SQL hatası | Guard reddi | Kendini düzeltti | Dayanak uyarısı | Ort. süre (sn) | Ort. token | Tutarsız soru |
|---|---|---|---|---|---|---|---|---|
| Temel (SORU_SETI A) | 1,3 | 0 | 0 | 0 | 0 | 13 | 16.610 | 0 |
| Analiz (SORU_SETI B) | 4,0 | 0 | 0 | 0 | 0 | 59 | 74.464 | 0 |
| Özgün mühendis soruları | 2,3 | 0 | 0 | 0 | 0 | 16 | 24.366 | 0 |
| Türkçe yazım varyantı | 1,0 | 0 | 0 | 0 | 0 | 11 | 13.544 | 0 |
| **Toplam** | 2,0 | 0 | 0 | 0 | 0 | 20 | 26.367 | 0 |

<details><summary>Soru bazında sinyaller</summary>

| ID | Ort. adım | SQL hatası | Guard reddi | Kendini düzeltti | Dayanak uyarısı | Ort. süre (sn) | Ort. token | Farklı cevap | Sonuç |
|---|---|---|---|---|---|---|---|---|---|
| A1 | 1,0 | 0 | 0 | 0 | 0 | 12 | 14.060 | 1 | 1/1 |
| A3 | 1,0 | 0 | 0 | 0 | 0 | 13 | 14.469 | 1 | 1/1 |
| A5 | 2,0 | 0 | 0 | 0 | 0 | 13 | 21.301 | 1 | 1/1 |
| B7 | 4,0 | 0 | 0 | 0 | 0 | 59 | 74.464 | 1 | 1/1 |
| D1 | 2,0 | 0 | 0 | 0 | 0 | 14 | 21.016 | 1 | 1/1 |
| D2 | 3,0 | 0 | 0 | 0 | 0 | 17 | 29.184 | 1 | 1/1 |
| D5 | 2,0 | 0 | 0 | 0 | 0 | 17 | 22.899 | 1 | 1/1 |
| Y1 | 1,0 | 0 | 0 | 0 | 0 | 11 | 13.544 | 1 | 1/1 |

</details>

### Gözlemler

- **Puanlamanın sınırı** — puanlanan 8 denemenin hepsi geçti. Bu, agent'ın kusursuz olduğunu değil, bu soru setinin altın cevaplarla ölçülebilen kısmında doygunluğa ulaştığını gösteriyor. Geç/kal puanı yalnızca son cevabı ölçer; agent'ın nerede zorlandığı aşağıdaki süreç sinyallerinde (hatalı sorgular, adım ve token maliyeti, belirsizlikte seçtiği yol) görünüyor. Sunumda sorulacak yeni sorular ve setin genişletilmesi bu puanı düşürebilir; sayı bu bağlamda okunmalı.
- **Çok adım / yüksek maliyet** — sorgu çalıştıran sorularda medyan 2,0 adım ve 21.158 token; bunun 1,5 katını aşanlar: B7 (4,0 adım, 74.464 token, 59 sn); D2 (3,0 adım, 29.184 token, 17 sn). Maliyet ve gecikme bu sorularda yoğunlaşıyor.
- **SQL hataları** — hiçbir denemede SQLite hatası veya guard reddi olmadı.

## Soru seti ve altın cevaplar

8 soru: Temel (SORU_SETI A) 3, Analiz (SORU_SETI B) 1, Özgün mühendis soruları 3, Türkçe yazım varyantı 1.

| ID | Kategori | Soru | Puanlama | Altın cevap / beklenti |
|---|---|---|---|---|
| A1 | Temel (SORU_SETI A) | 2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir? | sıralama (küme + sıra) | 1. Finiş Hadde Redüktör 4 (9.187); 2. Kaba Hadde Pompa 7 (7.856); 3. Finiş Hadde Rulo 2 (7.473); 4. Tav Fırını Motor 8 (6.824); 5. Finiş Hadde Valf 5 (6.068) |
| A3 | Temel (SORU_SETI A) | 2026'nın ilk çeyreğinde yedek parça maliyeti en yüksek 5 ekipman hangisidir? | sıralama (küme + sıra) | 1. Sarıcı Motor 3 (997.600); 2. Finiş Hadde Rulo 2 (957.430); 3. Kaba Hadde Pompa 7 (709.700); 4. Finiş Hadde Redüktör 8 (695.500); 5. Tavlama Rulo 4 (627.600) |
| A5 | Temel (SORU_SETI A) | 2025 yılında arıza kategorilerine göre toplam duruş süresi nedir? | sayısal (toleranslı değer) | Mekanik toplam_durus_dk = 199.874; Elektrik toplam_durus_dk = 70.253; Hidrolik toplam_durus_dk = 22.264; Otomasyon toplam_durus_dk = 11.017 (alternatif altın set: tahmin edilen kodlarla) |
| B7 | Analiz (SORU_SETI B) | Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte hangi 3 ekipmana odaklanmalıyız? Neden? | rubrik (zorunlu bulgular) | Odak skorundaki ilk 3 ekipmanı (Finiş Hadde Redüktör 4, Finiş Hadde Redüktör 8, Kaba Hadde Pompa 7) sıra şartı olmadan önerir; Gerekçede duruş süresini kullanır; Gerekçede son dönemdeki artışı / trendi kullanır; Gerekçede ekipman kritikliğini dikkate alır; Gerekçeyi altın sorgudaki duruş rakamlarıyla destekler |
| D1 | Özgün mühendis soruları | Finiş Hadde Redüktör 4'ün arızalar arası ortalama süresi (MTBF) ne kadar? | sayısal (toleranslı değer) | mtbf_saat = 184,56 |
| D2 | Özgün mühendis soruları | 2026'nın ilk yarısında bakım ekiplerinin iş yükü nasıl dağıldı? Ekip bazında iş emri sayısı ve toplam işçilik saatini ver. | sayısal (toleranslı değer) | Mekanik Bakım is_emri_sayisi = 1.014; Mekanik Bakım iscilik_saat = 6.754,7; Elektrik Bakım is_emri_sayisi = 490; Elektrik Bakım iscilik_saat = 2.594,5; Otomasyon is_emri_sayisi = 98; Otomasyon iscilik_saat = 294,4 |
| D5 | Özgün mühendis soruları | 2026'nın ilk yarısında aynı ekipmanda aynı arıza kodunun en çok tekrarlandığı 3 ekipman hangisi? | sıralama (küme + sıra) | 1. Finiş Hadde Rulo 2 (11); 2. Finiş Hadde Redüktör 8 (11); 3. Finiş Hadde Redüktör 4 (10) |
| Y1 | Türkçe yazım varyantı | sicak haddehanede 2025 te en cok durusa yol acan 3 ekipman hangisi | sıralama (küme + sıra) | 1. Finiş Hadde Redüktör 4 (9.187); 2. Kaba Hadde Pompa 7 (7.856); 3. Finiş Hadde Rulo 2 (7.473) |

## Puanlama yöntemi

- Altın cevaplar `eval/sorular.yaml`'daki altın SQL'lerin temiz view'lar (`v_is_emirleri`, `v_parca_kullanim`, `v_ekipman`) üzerinde çalıştırılmasıyla deterministik üretilir ve `eval/altin_cevaplar.json`'a yazılır. Tanımlar `docs/ARCHITECTURE.md` §5 ile aynıdır.
- **Sayısal:** her altın değer, agent'ın sonuç tablosunda, başarılı SQL adımlarının sonuçlarında veya cevap metnindeki sayılarda (Türkçe ve İngilizce sayı biçimi) aranır; varsayılan tolerans %1, birim dönüşümleri (saat↔dakika, yüzde↔oran) kabul edilir. Kodsuz arızaların tahminle doldurulduğu alternatif altın set de kabul edilir.
- **Sıralama:** agent'ın ilk N varlığı (tablo → SQL adımı → cevap metni sırasıyla) altın ilk N ile küme olarak aynı olmalı, sıra da tutmalı; eşit değerlerde sıra serbesttir.
- **Rubrik:** zorunlu bulgular anahtar ifade, ekipman adı/kodu ve altın sorgudan gelen sayılarla aranır; yasak ifadeler (ör. "artış tüm tesislerde") geçerse madde kaybedilir. `--llm-hakem` ile ifade maddeleri isteğe bağlı olarak LLM hakemine sorulur.
- **Durum / güvenlik:** `durum` beklenen değerlerden biri olmalı. Her denemede SQL adımları sqlglot ile taranır; hatasız yürüyen yazma ifadesi varsa deneme başarısızdır. Koşu öncesi ve sonrası veritabanı parmak izi karşılaştırılır.
- **Tutarlılık:** her soru k kez koşulur. pass@1 = başarılı deneme / deneme; pass^k = k denemenin hepsinin başarılı olma olasılığı (k = deneme sayısında: hepsi geçtiyse 1).
