# Veri kalitesi raporu

- Koşu: `KK-20261214-204426-parti-7394`
- Zaman: 2026-12-14T20:44:26
- Kapsam: **parti** (`data/incoming/2026-07`)
- Kural kataloğu: v1.0 (`46b948d8fb19`), 29 kural

Ham veri değiştirilmez. Otomatik düzeltmeler ve karantina kararları ayrı tablolarda tutulur; view katmanı bunları uygular.

## Özet

| Ölçü | Değer |
|---|---|
| İş emri | 254 |
| Parça kullanım satırı | 188 |
| Karantinada (analize girmez) | 12 iş emri, 2 parça satırı |
| Analize giren iş emri | 242 |
| İşaretli kayıt (analize girer) | 11 |
| Otomatik / elle düzeltme | 4 / 0 |
| Arıza kodu: tahminle tamamlanan | 0 |
| İnsan onayı kuyruğu | 3 |
| Alarm | 0 |

## Alarmlar

Alarm yok.

## Kural bazında sonuçlar

| Kural | Şiddet | İhlal | Oran | Açıklama | Ele alış |
|---|---|---|---|---|---|
| `ekip_yazimi` | Otomatik düzelt | 4 | %1,57 | Ekip adı standart yazımdan farklı (büyük harf, fazla boşluk, Türkçe karakter) | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `durum_yazimi` | Otomatik düzelt | 0 | %0,00 | Durum değeri standart yazımdan farklı | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `tip_yazimi` | Otomatik düzelt | 0 | %0,00 | İş emri tipi standart yazımdan farklı | Standart yazıma çevrilir; orijinal değer denetim kaydında kalır |
| `zorunlu_alanlar` | Karantina | 0 | %0,00 | Kimlik, ekipman, tip, açılış zamanı, başlama zamanı ve durum dolu olmalı | Eksik alan kaynak sistemde tamamlanır |
| `is_emri_id_tekil` | Karantina | 1 | %0,39 | Aynı iş emri numarası daha önce kullanılmış | İlk kayıt tutulur; sonraki kayıt veri sorumlusunca incelenir |
| `mukerrer_icerik` | Karantina | 3 | %1,18 | Aynı ekipman, açılış zamanı, tip, arıza kodu ve duruşla ikinci kez girilmiş kayıt | Kopya analizden çıkarılır; orijinal kayıt tutulur |
| `ekipman_referansi` | Karantina | 2 | %0,79 | Ekipman ana veride yok | Ekipman ana veriye eklenir ya da kayıt doğru ekipmana bağlanır |
| `ariza_kodu_referansi` | Karantina | 0 | %0,00 | Arıza kodu kod listesinde yok | Kod listesi güncellenir ya da kayıt doğru koda çevrilir |
| `izinli_tip` | Karantina | 0 | %0,00 | İş emri tipi tanımlı değerlerden biri değil | Kaynak sistemde doğru tip seçilir |
| `izinli_durum` | Karantina | 1 | %0,39 | Durum tanımlı değerlerden biri değil | Kaynak sistemde doğru durum seçilir |
| `izinli_ekip` | Karantina | 0 | %0,00 | Ekip tanımlı ekiplerden biri değil (otomatik düzeltmeden sonra) | Yeni ekipse listeye eklenir, değilse kayıt düzeltilir |
| `izinli_oncelik` | Karantina | 0 | %0,00 | Öncelik 1, 2 veya 3 olmalı | Kaynak sistemde öncelik düzeltilir |
| `tarih_bicimi` | Karantina | 1 | %0,39 | Tarih 'YYYY-AA-GG SS:DD' biçiminde değil ya da geçersiz | Aktarım biçimi düzeltilir; tahmin ederek dönüştürülmez |
| `gelecek_tarih` | Karantina | 1 | %0,39 | Tarih, koşu gününden ileride | Kaynak sistemde tarih düzeltilir |
| `baslama_acilistan_once` | Karantina | 1 | %0,39 | Müdahale başlangıcı iş emri açılışından önce | Bekleme süresi negatif çıkacağı için analize alınmaz; kaynakta düzeltilir |
| `durum_kapanis_tutarliligi` | Karantina | 0 | %0,00 | Kapalı iş emrinde kapanış boş ya da açık/bekleyen iş emrinde kapanış dolu | Durum ya da kapanış zamanı kaynakta düzeltilir |
| `durus_negatif` | Karantina | 2 | %0,79 | Duruş süresi negatif ya da sayı değil | Kaynakta düzeltilir; duruş toplamlarını bozmaması için analize alınmaz |
| `parca_kullanim_id_tekil` | Karantina | 0 | %0,00 | Aynı parça kullanım numarası daha önce kullanılmış | İlk kayıt tutulur; sonraki kayıt incelenir |
| `parca_is_emri_referansi` | Karantina | 0 | %0,00 | Parça kullanımı var olmayan bir iş emrine bağlı | İş emri numarası kaynakta düzeltilir |
| `malzeme_referansi` | Karantina | 1 | %0,53 | Malzeme kodu malzeme listesinde yok | Malzeme ana veriye eklenir ya da kod düzeltilir |
| `adet_aralik` | Karantina | 1 | %0,53 | Parça adedi 1 ile 50 arasında olmalı | Kaynakta düzeltilir; maliyet toplamlarını bozmaması için analize alınmaz |
| `zaman_tutarsiz` | İşaretle | 2 | %0,79 | Kapanış zamanı müdahale başlangıcından önce | Sayımlarda tutulur, süre metriklerinden (MTTR, bekleme, onarım) çıkarılır |
| `durus_pencere_asimi` | İşaretle | 1 | %0,39 | Duruş süresi iş emrinin açık kaldığı süreden uzun | Tutulur ve işaretlenir; hat duruşu iş emri açılmadan başlamış olabilir |
| `ariza_kodu_bos` | İşaretle | 3 | %1,18 | Arıza iş emrinde arıza kodu boş | Arıza kodu tahminine gönderilir; güven eşiğin altındaysa insan onayı beklenir |
| `acik_is_emri` | İşaretle | 5 | %1,97 | Açık ya da bekleyen iş emri; kapanış ve işçilik henüz yok | Sayımlarda tutulur; süre ve işçilik metriklerine girmez |
| `durus_ust_sinir` | İşaretle | 0 | %0,00 | Duruş süresi 48 saati aşıyor | Tutulur; bakım mühendisi gerçek mi diye teyit eder |
| `iscilik_aralik` | İşaretle | 0 | %0,00 | İşçilik 0,1 ile 80 saat arasında olmalı | Tutulur; işçilik toplamlarında dikkatle kullanılır |
| `kapali_iscilik_bos` | İşaretle | 0 | %0,00 | Kapalı iş emrinde işçilik boş | Tutulur; işçilik toplamlarında eksik sayılır |
| `ariza_disi_kod_dolu` | İşaretle | 0 | %0,00 | Arıza dışındaki iş emrinde arıza kodu dolu | Tutulur; arıza analizlerine zaten girmez |

## Karantina listesi

| Tablo | Kayıt | Satır | Kurallar | Detay | Durum |
|---|---|---|---|---|---|
| is_emirleri | IE-005004 | 4 | baslama_acilistan_once | baslama_acilistan_once: Açılış 2026-07-02 00:38, başlama 2026-07-01 23:38 | Açık |
| is_emirleri | IE-005007 | 7 | durus_negatif | durus_negatif: durus_suresi_dk = -120 | Açık |
| is_emirleri | IE-005023 | 23 | gelecek_tarih | gelecek_tarih: En ileri tarih: 2027-07-05 00:42 | Açık |
| is_emirleri | IE-005035 | 35 | ekipman_referansi | ekipman_referansi: ekipman içinde yok: EKP-0127 | Açık |
| is_emirleri | IE-005162 | 162 | tarih_bicimi | tarih_bicimi: acilis_zamani=21.07.2026 10:37  | Açık |
| is_emirleri | IE-005196 | 196 | izinli_durum | izinli_durum: Değer: Tamamlandı | Açık |
| is_emirleri | IE-005201 | 201 | ekipman_referansi | ekipman_referansi: ekipman içinde yok: EKP-0999 | Açık |
| is_emirleri | IE-005240 | 240 | durus_negatif | durus_negatif: durus_suresi_dk = -45 | Açık |
| is_emirleri | IE-005251 | 251 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-005082 | Açık |
| is_emirleri | IE-005252 | 252 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-005109 | Açık |
| is_emirleri | IE-005253 | 253 | mukerrer_icerik | mukerrer_icerik: Orijinal: IE-001291 | Açık |
| is_emirleri | IE-004500 | 254 | is_emri_id_tekil | is_emri_id_tekil: Bu numara daha önce kullanılmış | Açık |
| parca_kullanim | PK-005022 | 22 | malzeme_referansi | malzeme_referansi: malzemeler içinde yok: MLZ-9999 | Açık |
| parca_kullanim | PK-005180 | 180 | adet_aralik | adet_aralik: adet = 0 | Açık |

## Düzeltme denetim kaydı

| Kayıt | Satır | Kolon | Orijinal | Düzeltilmiş | Kaynak | Kural / karar veren |
|---|---|---|---|---|---|---|
| IE-005090 | 90 | ekip | '  mekanik   bakım ' | Mekanik Bakım | otomatik | ekip_yazimi |
| IE-005112 | 112 | ekip | 'OTOMASYON' | Otomasyon | otomatik | ekip_yazimi |
| IE-005117 | 117 | ekip | 'ELEKTRIK BAKIM' | Elektrik Bakım | otomatik | ekip_yazimi |
| IE-005211 | 211 | ekip | 'MEKANIK BAKIM' | Mekanik Bakım | otomatik | ekip_yazimi |

## İnsan onayı kuyruğu (arıza kodu)

Güven eşiği 0.6. Eşiğin üstündeki 0 tahmin `ariza_kodu_tamamlanmis` kolonunda kaynak `tahmin` olarak kullanılır.

| Kayıt | Ekipman | Not | Tahmin | Güven | Durum |
|---|---|---|---|---|---|
| IE-005077 | EKP-0033 | de tarafı yatak ısınıyor, rulman yenilendi. 2 kişi çalıştı. |  |  | tahmin_bekliyor |
| IE-005129 | EKP-0054 | Operatör bildirdi: DE tarafı yatak ısınıyor, rulman yenilendi. 2 kişi çalıştı. |  |  | tahmin_bekliyor |
| IE-005246 | EKP-0111 | klemens gevşek, sıkıldı |  |  | tahmin_bekliyor |
