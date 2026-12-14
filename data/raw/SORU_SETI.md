# FDE Case Study – Soru Seti ve Veri Seti

Bu paket, **Bakım Analiz Asistanı** case çalışması için ihtiyacınız olan veri setini ve agent'ınızın cevaplaması beklenen soruları içerir. Görev tanımı, teslim edilecekler ve değerlendirme kriterleri için size ayrıca iletilen case dokümanına bakınız.

## Paket içeriği

| Dosya | Açıklama |
|---|---|
| `bakim.db` | Tüm tabloları içeren SQLite veritabanı |
| `ekipman.csv` | Ekipman ana verisi (126 satır) |
| `is_emirleri.csv` | Arıza, planlı bakım ve kestirimci bakım iş emirleri (4.815 satır) |
| `ariza_kodlari.csv` | Arıza kodları ve kategorileri (12 satır) |
| `parca_kullanim.csv` | İş emirlerinde kullanılan yedek parçalar (3.702 satır) |
| `malzemeler.csv` | Malzeme adı, birim fiyat (TL) ve stok adedi (17 satır) |
| `SORU_SETI.md` | Bu doküman |

CSV dosyaları ile `bakim.db` aynı veriyi içerir; dilediğinizi kullanabilirsiniz. Veri sentetiktir ve 01.01.2025 – 30.06.2026 dönemini kapsar. Gerçek hayattaki bakım verilerinde olduğu gibi bazı kalite sorunları içerebilir.

## Veri sözlüğü

### ekipman

| Alan | Açıklama |
|---|---|
| `ekipman_id` | Ekipman numarası |
| `ekipman_adi` | Ekipman adı |
| `tesis` | Çelikhane, Sıcak Haddehane, Soğuk Haddehane, Yardımcı Tesisler |
| `hat` | Tesis içindeki hat (örn. Finiş Hadde, Sürekli Döküm) |
| `ekipman_tipi` | Motor, Pompa, Redüktör, Rulo, Hidrolik Ünite, Fan, Kompresör, Vinç, Valf |
| `kritiklik` | A (en kritik), B, C |
| `devreye_alma_tarihi` | Ekipmanın devreye alındığı tarih |

### is_emirleri

| Alan | Açıklama |
|---|---|
| `is_emri_id` | İş emri numarası |
| `ekipman_id` | İlgili ekipman |
| `is_emri_tipi` | Arıza, Planlı Bakım, Kestirimci |
| `ariza_kodu` | Arıza kodu (yalnızca arıza iş emirlerinde) |
| `oncelik` | 1 (acil) – 3 (normal) |
| `acilis_zamani` | İş emrinin açıldığı zaman |
| `baslama_zamani` | Müdahalenin başladığı zaman |
| `kapanis_zamani` | İş emrinin kapatıldığı zaman (açık iş emirlerinde boş) |
| `durus_suresi_dk` | Arızanın neden olduğu hat duruşu (dakika) |
| `iscilik_saat` | Harcanan toplam işçilik (saat) |
| `ekip` | Mekanik Bakım, Elektrik Bakım, Otomasyon |
| `durum` | Açık, Beklemede, Kapalı |
| `aciklama` | Teknisyenin serbest metin notu |

### ariza_kodlari

| Alan | Açıklama |
|---|---|
| `ariza_kodu` | Arıza kodu (örn. M01) |
| `ariza_kategorisi` | Mekanik, Elektrik, Hidrolik, Otomasyon |
| `aciklama` | Arıza kodunun açıklaması |

### parca_kullanim

| Alan | Açıklama |
|---|---|
| `kullanim_id` | Kayıt numarası |
| `is_emri_id` | Parçanın kullanıldığı iş emri |
| `malzeme_kodu` | Kullanılan malzeme |
| `adet` | Kullanılan miktar |

### malzemeler

| Alan | Açıklama |
|---|---|
| `malzeme_kodu` | Malzeme kodu |
| `malzeme_adi` | Malzeme adı |
| `birim_fiyat_tl` | Birim fiyat (TL) |
| `stok_adedi` | Güncel stok adedi |

## Soru seti

Agent'ınızın aşağıdaki soruları yanıtlaması beklenmektedir. Her soru için agent'ın verdiği cevabı, kullandığı sorgu(lar)ı ve varsa yaptığı varsayımları teslim dosyalarınıza ekleyiniz.

Sorulardaki bazı kavramlar (örneğin "onarım süresi", "odaklanmak") bilerek tam tanımlanmamıştır. Kullandığınız tanımı açıkça belirtmeniz yeterlidir.

### Bölüm A – Temel sorular

Bu sorular agent'ın veriyi doğru anlayıp sorgulayabildiğini gösterir.

1. 2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir?
2. A kritiklikteki pompaların ortalama onarım süresi (MTTR) nedir?
3. 2026'nın ilk çeyreğinde yedek parça maliyeti en yüksek 5 ekipman hangisidir?
4. Şu anda açık veya beklemede olan arıza iş emirlerinin kritikliğe göre dağılımı nedir?
5. 2025 yılında arıza kategorilerine göre toplam duruş süresi nedir?
6. Tesis bazında planlı bakım iş emirlerinin toplam iş emirleri içindeki payı nedir?

### Bölüm B – Analiz soruları

Bu sorular tek bir sorguyla cevaplanamaz. Agent'ın veriyi birden fazla açıdan inceleyip gerekçeli bir sonuca ulaşması beklenir.

7. Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte hangi 3 ekipmana odaklanmalıyız? Neden?
8. Rulman kaynaklı arızalar artma eğiliminde mi? Artış varsa belirli tesis veya hatlarda mı yoğunlaşıyor, yoksa genel mi?

### Bölüm C – Veri zenginleştirme

9. Bazı arıza iş emirlerinde `ariza_kodu` alanı boş bırakılmıştır, ancak teknisyen notu (`aciklama`) mevcuttur. Bu kayıtların arıza kodunu tahmin ediniz ve sonuçları `is_emri_id`, `tahmin_edilen_kod` ve (varsa) `guven_skoru` kolonlarını içeren bir CSV dosyası olarak teslim ediniz. Tahminlerinizin doğruluğunu nasıl ölçtüğünüzü açıklayınız.

### Bölüm D – Kendi test setiniz

10. Yukarıdaki sorulara ek olarak, bir bakım mühendisinin sorabileceğini düşündüğünüz en az 5 soru belirleyiniz. Bunları beklenen cevaplarıyla birlikte agent'ınızın test setine ekleyiniz. Agent'ın yanlış cevap verdiği veya zorlandığı soruları da raporlayınız.

Sunum sırasında agent'ınıza bu listede yer almayan sorular da yöneltilecektir.

## Sorularınız için

Case'in ilk 3 günü içinde veri veya ihtiyaç hakkındaki sorularınızı e-posta ile iletebilirsiniz.

Başarılar dileriz.
