# Veri kalitesi raporu

- Koşu: `KK-20261216-210439-tam-41c3`
- Zaman: 2026-12-16T21:04:39
- Kapsam: **tam** (`/Users/murathan.bakti/Documents/projects/bakim-analiz-asistani/data/processed/bakim_analiz.tmp`)
- Kural kataloğu: v1.0 (`0e3d248383f6`), 28 kural

Ham veri değiştirilmez. Otomatik düzeltmeler ve karantina kararları ayrı tablolarda tutulur; view katmanı bunları uygular.

## Özet

| Ölçü | Değer |
|---|---|
| İş emri | 4.815 |
| Parça kullanım satırı | 3.702 |
| Karantinada (analize girmez) | 15 iş emri, 0 parça satırı |
| Analize giren iş emri | 4.800 |
| İşaretli kayıt (analize girer) | 109 |
| Otomatik / elle düzeltme | 30 / 0 |
| Arıza kodu: tahminle tamamlanan | 25 |
| İnsan onayı kuyruğu | 0 |
| Alarm | 0 |

## Alarmlar

Alarm yok.

## Kural bazında sonuçlar

| Kural | Şiddet | İhlal | Oran | Açıklama | Ele alış |
|---|---|---|---|---|---|
| `ekip_yazimi` | Otomatik düzelt | 30 | %0,62 | Ekip adı standart yazımdan farklı (büyük harf, fazla boşluk, Türkçe karakter) | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `durum_yazimi` | Otomatik düzelt | 0 | %0,00 | Durum değeri standart yazımdan farklı | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `tip_yazimi` | Otomatik düzelt | 0 | %0,00 | İş emri tipi standart yazımdan farklı | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `zorunlu_alanlar` | Karantina | 0 | %0,00 | Kimlik, ekipman, tip, açılış zamanı, başlama zamanı ve durum dolu olmalı | Eksik alan kaynak sistemde tamamlanır |
| `is_emri_id_tekil` | Karantina | 0 | %0,00 | Aynı iş emri numarası daha önce kullanılmış | İlk kayıt tutulur; sonraki kayıt veri sorumlusunca incelenir |
| `mukerrer_icerik` | Karantina | 15 | %0,31 | Aynı ekipman, açılış zamanı, tip, arıza kodu ve duruşla ikinci kez girilmiş kayıt | Kopya analizden çıkarılır; orijinal kayıt tutulur |
| `ekipman_referansi` | Karantina | 0 | %0,00 | Ekipman ana veride yok | Ekipman ana veriye eklenir ya da kayıt doğru ekipmana bağlanır |
| `ariza_kodu_referansi` | Karantina | 0 | %0,00 | Arıza kodu kod listesinde yok | Kod listesi güncellenir ya da kayıt doğru koda çevrilir |
| `izinli_tip` | Karantina | 0 | %0,00 | İş emri tipi tanımlı değerlerden biri değil | Kaynak sistemde doğru tip seçilir |
| `izinli_durum` | Karantina | 0 | %0,00 | Durum tanımlı değerlerden biri değil | Kaynak sistemde doğru durum seçilir |
| `izinli_ekip` | Karantina | 0 | %0,00 | Ekip tanımlı ekiplerden biri değil (otomatik düzeltmeden sonra) | Yeni ekipse listeye eklenir, değilse kayıt düzeltilir |
| `izinli_oncelik` | Karantina | 0 | %0,00 | Öncelik 1, 2 veya 3 olmalı | Kaynak sistemde öncelik düzeltilir |
| `tarih_bicimi` | Karantina | 0 | %0,00 | Tarih 'YYYY-AA-GG SS:DD' biçiminde değil ya da geçersiz | Aktarım biçimi düzeltilir; tahmin ederek dönüştürülmez |
| `gelecek_tarih` | Karantina | 0 | %0,00 | Tarih, koşu gününden ileride | Kaynak sistemde tarih düzeltilir |
| `baslama_acilistan_once` | Karantina | 0 | %0,00 | Müdahale başlangıcı iş emri açılışından önce | Bekleme süresi negatif çıkacağı için analize alınmaz; kaynakta düzeltilir |
| `durum_kapanis_tutarliligi` | Karantina | 0 | %0,00 | Kapalı iş emrinde kapanış boş ya da açık/bekleyen iş emrinde kapanış dolu | Durum ya da kapanış zamanı kaynakta düzeltilir |
| `durus_negatif` | Karantina | 0 | %0,00 | Duruş süresi negatif ya da sayı değil | Kaynakta düzeltilir; duruş toplamlarını bozmaması için analize alınmaz |
| `parca_kullanim_id_tekil` | Karantina | 0 | %0,00 | Aynı parça kullanım numarası daha önce kullanılmış | İlk kayıt tutulur; sonraki kayıt incelenir |
| `parca_is_emri_referansi` | Karantina | 0 | %0,00 | Parça kullanımı var olmayan bir iş emrine bağlı | İş emri numarası kaynakta düzeltilir |
| `malzeme_referansi` | Karantina | 0 | %0,00 | Malzeme kodu malzeme listesinde yok | Malzeme ana veriye eklenir ya da kod düzeltilir |
| `adet_aralik` | Karantina | 0 | %0,00 | Parça adedi en az 1 olmalı ya da sayı değil | Kaynakta düzeltilir; maliyet toplamlarını bozmaması için analize alınmaz |
| `zaman_tutarsiz` | İşaretle | 15 | %0,31 | Kapanış zamanı müdahale başlangıcından önce | Sayımlarda tutulur, süre metriklerinden (MTTR, bekleme, onarım) çıkarılır |
| `durus_pencere_asimi` | İşaretle | 33 | %0,69 | Duruş süresi iş emrinin açık kaldığı süreden uzun | Tutulur ve işaretlenir; hat duruşu iş emri açılmadan başlamış olabilir |
| `ariza_kodu_bos` | İşaretle | 25 | %0,52 | Arıza iş emrinde arıza kodu boş | Arıza kodu tahminine gönderilir; tahmin insan onayı gerektiriyorsa kuyruğa düşer |
| `acik_is_emri` | İşaretle | 47 | %0,98 | Açık ya da bekleyen iş emri; kapanış ve işçilik henüz yok | Sayımlarda tutulur; süre ve işçilik metriklerine girmez |
| `iscilik_negatif` | İşaretle | 0 | %0,00 | İşçilik negatif ya da sayı değil | Tutulur; işçilik toplamlarında dikkatle kullanılır |
| `kapali_iscilik_bos` | İşaretle | 0 | %0,00 | Kapalı iş emrinde işçilik boş | Tutulur; işçilik toplamlarında eksik sayılır |
| `ariza_disi_kod_dolu` | İşaretle | 0 | %0,00 | Arıza dışındaki iş emrinde arıza kodu dolu | Tutulur; arıza analizlerine zaten girmez |

## Karantina listesi

| Tablo | Kayıt | Satır | Kurallar | Detay | Durum |
|---|---|---|---|---|---|
| is_emirleri | IE-004807 | 719 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001288 | Açık |
| is_emirleri | IE-004803 | 1059 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-003672 | Açık |
| is_emirleri | IE-004810 | 1295 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001188 | Açık |
| is_emirleri | IE-004814 | 1320 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-003583 | Açık |
| is_emirleri | IE-004811 | 1632 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-004090 | Açık |
| is_emirleri | IE-004808 | 2113 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-003285 | Açık |
| is_emirleri | IE-004815 | 2222 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-004642 | Açık |
| is_emirleri | IE-004809 | 2365 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-002924 | Açık |
| is_emirleri | IE-004802 | 2387 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001495 | Açık |
| is_emirleri | IE-004804 | 2466 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-002747 | Açık |
| is_emirleri | IE-004813 | 3417 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-003723 | Açık |
| is_emirleri | IE-004812 | 3899 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001262 | Açık |
| is_emirleri | IE-004805 | 4445 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-000366 | Açık |
| is_emirleri | IE-004806 | 4450 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001125 | Açık |
| is_emirleri | IE-004801 | 4521 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-002020 | Açık |

## Düzeltme denetim kaydı

| Kayıt | Satır | Kolon | Orijinal | Düzeltilmiş | Kaynak | Kural / karar veren |
|---|---|---|---|---|---|---|
| IE-001813 | 259 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-002446 | 279 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-000545 | 361 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-000125 | 490 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-003111 | 748 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-004357 | 833 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-001624 | 950 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-002248 | 959 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-004392 | 1136 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-002778 | 1280 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-001872 | 1392 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-001139 | 1450 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-002096 | 1715 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-004547 | 1772 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-003697 | 1836 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-000219 | 2063 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-004594 | 2242 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-001388 | 2461 | ekip | 'OTOMASYON' | Otomasyon | otomatik | ekip_yazimi |
| IE-000837 | 2595 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-003228 | 2700 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-001127 | 2835 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-000189 | 3036 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-002073 | 3130 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-001060 | 3546 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-000200 | 3632 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-002555 | 3938 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-003607 | 4580 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-001591 | 4744 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-004502 | 4791 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-002657 | 4801 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |

## İnsan onayı kuyruğu (arıza kodu)

Tahmin yalnızca modelin oyları oybirliğiyle aynı kodu verdiyse ve ekip ile bilinen ifade kontrollerinden geçtiyse insan onayı olmadan kabul edilir. Bu koşulu sağlayan 25 tahmin `ariza_kodu_tamamlanmis` kolonunda kaynak `tahmin` olarak kullanılır; diğerleri aşağıdaki kuyrukta onay bekler.

Kuyruk boş.

## Kalite trendi (son koşular)

| Koşu | Kapsam | İş emri | Karantina | İşaretli | mukerrer_icerik | zaman_tutarsiz | ariza_kodu_bos | ekip_yazimi |
|---|---|---|---|---|---|---|---|---|
| KK-20261214-204157-tam-fdf3 | tam | 4815 | 15 | 109 | %0,31 | %0,31 | %0,52 | %0,62 |
| KK-20261214-204203-parti-594b | parti | 254 | 14 | 11 | %1,18 | %0,79 | %1,18 | %1,57 |
| KK-20261216-210439-tam-41c3 | tam | 4815 | 15 | 109 | %0,31 | %0,31 | %0,52 | %0,62 |
