# Veri Kalitesi: Sürekli Veri Akışında İşletme Modeli

Bu doküman, asistan her gün kullanılırken yeni gelen bakım verisinin nasıl kontrol edileceğini, hatalı kayıtların kim tarafından ve nasıl çözüleceğini, kalitenin zaman içinde nasıl izleneceğini anlatır. Anlatılan her adım kodda çalışır durumdadır.

## 1. Kısaca

- Kurallar tek bir dosyada, bildirimsel olarak tanımlıdır: `src/bakim/veri_kalitesi/kurallar.yaml` (28 kural).
- Her kuralın üç şiddetinden biri vardır:
  - **otomatik_duzelt**: Anlamı belli, deterministik yazım farkları (`MEKANIK BAKIM` → `Mekanik Bakım`). Ham değer değişmez; düzeltme, eski ve yeni değeriyle denetim tablosuna yazılır.
  - **karantina**: Kayıt analize girmez, veri sorumlusunun kararını bekler (bilinmeyen ekipman, negatif duruş, mükerrer kayıt...).
  - **isaretle**: Kayıt analize girer ama bayraklıdır (kapanış < müdahale, kodu boş arıza...). İlgili metrik bu kaydı ya dışarıda bırakır ya da tahminle tamamlar.
- **Ham veri hiçbir zaman yerinde değiştirilmez.** Düzeltmeler `dq_duzeltme`, karantina `dq_karantina` tablosundadır; view katmanı (`sql/views.sql`) bunları uygular.
- Her koşu bir koşu kimliğiyle `data/kalite/kalite_gecmisi.db`'ye yazılır; trend buradan izlenir; bir kuralın ihlal oranı geçmişe göre istatistiksel olarak anlamlı artarsa alarm üretilir.

## 2. Veri nasıl gelir, hangi sırayla kontrol edilir

Varsayılan işleyiş: CMMS (bakım yönetim sistemi) her gece ya da ay sonunda iş emri ve parça kullanımı dışa aktarımı üretir. Bu dosyalar `data/incoming/<dönem>/` altına `is_emirleri.csv` ve `parca_kullanim.csv` olarak düşer. SQLite dosyası da kabul edilir.

```mermaid
flowchart TD
    CMMS[CMMS dışa aktarımı] --> IN[data/incoming/2026-07/]
    IN --> K["veri_kontrol.py --parti<br/>(önizleme: mevcut veriyle birlikte kontrol)"]
    K --> R[Rapor + terminal özeti<br/>reports/veri_kalitesi_raporu.md]
    K --> G[(kalite_gecmisi.db<br/>trend, alarm)]
    R --> VS{Veri sorumlusu}
    VS -->|kararlar.csv| B
    IN --> B["build_db.py<br/>ham kopya + parti + kurallar"]
    B --> DQ[(dq_duzeltme<br/>dq_karantina<br/>dq_bulgu)]
    DQ --> V[View katmanı<br/>v_is_emirleri, v_parca_kullanim,<br/>v_veri_kalitesi]
    V --> AG[Agent]
```

Bir partinin içinde kontrol sırası sabittir (`src/bakim/veri_kalitesi/motor.py`):

1. **Otomatik düzeltmeler** (ekip, durum, tip yazımı). Sonraki kurallar düzeltilmiş değeri görür; böylece `MEKANIK BAKIM` "tanımsız ekip" diye karantinaya düşmez.
2. **Veri sorumlusunun elle düzeltmeleri** (`kararlar.csv` içindeki `duzelt` satırları).
3. **Karantina kuralları.** Tekillik ve mükerrerlik kontrolleri yalnızca partinin kendi içinde değil, mevcut veriyle birlikte yapılır. Geçen aydan tekrar gönderilen bir iş emri de yakalanır.
4. **İşaretleme kuralları**, yalnızca analize giren kayıtlarda. Karantinadaki bir kaydı ayrıca işaretlemek anlamsızdır; serbest bırakıldığında bir sonraki koşuda değerlendirilir.
5. **Arıza kodu kuyruğu.** Kodu boş arızalar tahmin ve insan onayı döngüsüne girer (bkz. §6).

## 3. Kural kataloğu

| Kural | Şiddet | Ne kontrol eder |
|---|---|---|
| `ekip_yazimi`, `durum_yazimi`, `tip_yazimi` | otomatik_duzelt | Büyük/küçük harf, fazla boşluk, Türkçe karakter farkı |
| `zorunlu_alanlar` | karantina | Kimlik, ekipman, tip, açılış, başlama, durum dolu |
| `is_emri_id_tekil` | karantina | Aynı iş emri numarası daha önce kullanılmış |
| `mukerrer_icerik` | karantina | Aynı ekipman + açılış + tip + kod + duruş (view'daki tanımın aynısı) |
| `ekipman_referansi`, `ariza_kodu_referansi` | karantina | Ekipman / arıza kodu ana veride var mı |
| `izinli_tip`, `izinli_durum`, `izinli_ekip`, `izinli_oncelik` | karantina | Tanımlı değer listesi |
| `tarih_bicimi` | karantina | `YYYY-AA-GG SS:DD` ve geçerli tarih |
| `gelecek_tarih` | karantina | Koşu gününden ileri tarih |
| `baslama_acilistan_once` | karantina | Müdahale, açılıştan önce |
| `durum_kapanis_tutarliligi` | karantina | Kapalı ama kapanış boş / açık ama kapanış dolu |
| `durus_negatif` | karantina | Duruş < 0 ya da sayı değil |
| `parca_kullanim_id_tekil`, `parca_is_emri_referansi`, `malzeme_referansi`, `adet_aralik` | karantina | Parça kullanımı tekillik, referans, adet en az 1 ve sayı |
| `zaman_tutarsiz` | isaretle | Kapanış < müdahale başlangıcı (süre metriklerinden çıkar) |
| `durus_pencere_asimi` | isaretle | Duruş, iş emrinin açık kaldığı süreden uzun |
| `ariza_kodu_bos` | isaretle | Arızada kod boş → tahmin + onay kuyruğu |
| `acik_is_emri` | isaretle | Açık/bekleyen iş emri, süre ve işçilik yok |
| `iscilik_negatif` | isaretle | İşçilik < 0 ya da sayı değil |
| `kapali_iscilik_bos`, `ariza_disi_kod_dolu` | isaretle | Tutarlılık uyarıları |

Kural tipleri: `normalize`, `zorunlu`, `izinli_degerler`, `referans`, `aralik`, `tarih_bicimi` bildirimseldir ve `katalog.py` tarafından SQL'e çevrilir. Bunlara uymayan durumlar için `sql` tipiyle serbest sorgu yazılır. Her kural sorgusu `_satir`, `kayit_id` ve `detay` döndürür. SQL kurallarında kontrol edilen kayıtlar `is_emirleri` / `parca_kullanim`, mevcut veriyle birlikte tüm kayıtlar `tum_is_emirleri` / `tum_parca_kullanim` (kolon `_kaynak`: `onceki` ya da `kontrol`), referanslar `ekipman`, `malzemeler`, `ariza_kodlari` adıyla kullanılır; `:bugun` parametresi koşu günüdür.

### Mevcut veride sonuç

Kurallar 4.815 kayıtlık mevcut veride koşunca bilinen bulguların hepsi aynen çıkar ve view katmanıyla çelişmez:

| Bulgu | Kural | Kayıt | Sonuç |
|---|---|---|---|
| Mükerrer iş emri (IE-004801–004815) | `mukerrer_icerik` | 15 | Karantina; `v_mukerrer_is_emirleri` ile aynı küme |
| Kapanış < müdahale başlangıcı | `zaman_tutarsiz` | 15 | İşaretli |
| Duruş > açık kalma süresi | `durus_pencere_asimi` | 33 | İşaretli (34. kayıt bir mükerrer, karantinada) |
| Arızada kod boş | `ariza_kodu_bos` | 25 | İşaretli; 25'inin tahmini insan onayı gerektirmedi (`insan_onayi = False`), tahminle tamamlandı, onay kuyruğu boş |
| Ekip adı büyük harf | `ekip_yazimi` | 30 | Otomatik düzeltildi, 30 satır denetim kaydında |
| Açık/bekleyen iş emri | `acik_is_emri` | 47 | İşaretli |

Analize giren iş emri sayısı **4.800**'dür. Entegrasyondan önce ve sonra `v_is_emirleri`, `v_parca_kullanim`, `v_ekipman` satır satır aynıdır; eval altın cevapları da değişmez.

## 4. Ham veri değişmez: düzeltme ve denetim tabloları

| Tablo | İçerik |
|---|---|
| `dq_duzeltme` | Tablo, satır (rowid), kayıt, kolon, **eski değer**, yeni değer, kaynak (`otomatik` / `elle`), kural ya da karar veren, koşu kimliği |
| `dq_karantina` | Tablo, satır, kayıt, ihlal edilen kurallar, detay, durum (`acik` / `serbest` / `reddedildi`), karar veren |
| `dq_bulgu` | Bu derlemedeki her ihlal |

`v_is_emirleri`, ham `is_emirleri` satırını okurken `dq_duzeltme`'deki değeri varsa onun yerine koyar ve `dq_karantina`'da açık ya da reddedilmiş satırları dışlar. Parça kullanımı için de aynısı `v_parca_kullanim`'de geçerlidir. Karantina satır numarasıyla (rowid) tutulur; bu sayede aynı numarayla gelen ikinci kayıt dışlanırken ilk kayıt görünür kalır.

`v_veri_kalitesi` önceki sorun türlerine ek olarak `karantina` ve `parca_karantina` satırlarını gösterir. Mevcut veride bu ikisi boştur; yalnızca yeni veride karantinaya düşen kayıt olursa görünürler.

## 5. Karantinadaki kayıt nasıl çözülür, kim çözer

**Veri sorumlusu** (bakım planlama ekibinden bir kişi; CMMS'e yazma yetkisi olan) karantina listesini her koşudan sonra raporda görür. Her kayıt için üç karardan birini verir ve `data/kalite/kararlar.csv`'ye bir satır ekler:

| İşlem | Ne zaman | Etkisi |
|---|---|---|
| `duzelt` | Doğru değer biliniyor (ör. duruş -45 değil 45) | Değer `dq_duzeltme`'ye `elle` kaynağıyla yazılır, kurallar düzeltilmiş değerle yeniden koşar; sorun kalmazsa kayıt karantinadan çıkar |
| `serbest_birak` | Kural takılsa da kayıt doğru (ör. aynı ekipmana aynı dakikada gerçekten iki ayrı iş emri açılmış) | Kayıt olduğu gibi analize girer, bulgu kayıtta kalır |
| `reddet` | Kayıt gerçekten hatalı ya da test kaydı, teyit edilmiş kopya | Kalıcı olarak analiz dışında |

```csv
tablo,kayit_id,islem,kolon,yeni_deger,karar_veren,tarih,gerekce
is_emirleri,IE-005007,duzelt,durus_suresi_dk,120,a.yilmaz,2026-08-02,Operatör formunda işaret hatası
is_emirleri,IE-005201,reddet,,,a.yilmaz,2026-08-02,Test kaydı
```

Elle düzeltilebilen kolonlar `kararlar.py`'de sabittir (ekipman, tip, öncelik, zamanlar, duruş, işçilik, ekip, durum). İş emri numarası ve arıza kodu bu yoldan değiştirilmez: numara kaynak sistemin işidir, arıza kodunun kendi onay döngüsü vardır.

Karantinadaki kaydın ne kadar sürede çözüleceği veri sorumlusu ve bakım planlamayla birlikte belirlenir. Kalıcı çözüm her zaman kaynak sistemdedir; `kararlar.csv` köprüdür. CMMS'te düzeltilen kayıt bir sonraki dışa aktarımda doğru gelir.

## 6. Kaynak sistemde önleme

Karantinaya düşen her hata türü aslında CMMS formunda önlenebilir. Kalite raporu, hangi önlemin önce alınacağını sayılarla gösterir.

| Kural | CMMS'te önlem |
|---|---|
| `ekip_yazimi`, `izinli_ekip` | Ekip serbest metin değil, açılır liste |
| `zorunlu_alanlar`, `ariza_kodu_bos` | Arıza tipinde arıza kodu zorunlu alan; kapatırken işçilik zorunlu |
| `gelecek_tarih`, `tarih_bicimi` | Tarih seçici; ileri tarih engeli; dışa aktarımda tek tarih biçimi |
| `baslama_acilistan_once`, `zaman_tutarsiz` | Formda "başlama ≥ açılış", "kapanış ≥ başlama" doğrulaması |
| `ekipman_referansi` | Ekipman listeden seçilir; yeni ekipman önce ana veriye girilir |
| `durum_kapanis_tutarliligi` | "Kapalı" durumuna geçerken kapanış zamanı otomatik dolar |
| `mukerrer_icerik`, `is_emri_id_tekil` | Aynı ekipmana aynı dakikada ikinci iş emri açılırken uyarı; numara sistemce verilir |
| `durus_negatif`, `adet_aralik`, `iscilik_negatif` | Sayısal alanlarda mantıksal alt sınır (duruş ve işçilik ≥ 0, adet ≥ 1) |

## 7. Arıza kodu tahminlerinin insan onayı döngüsü

```mermaid
flowchart LR
    A[Kodu boş arıza] --> T[predict_codes.py<br/>LLM few-shot oyları + kontroller]
    T -->|insan_onayi = 0| OK[ariza_kodu_tamamlanmis<br/>kaynak = tahmin]
    T -->|insan_onayi = 1| Q[İnsan onayı kuyruğu]
    A -->|henüz tahmin yok| Q
    Q --> M[Bakım mühendisi kodu seçer]
    M --> C[CMMS'te kod girilir]
    M --> F[Onaylı örnek<br/>few-shot havuzuna eklenir]
```

- Tahmin insan onayı olmadan yalnızca şu durumda kabul edilir: modelin bütün oyları aynı kodu verdi, kod iş emrini kapatan ekibin geçmişte girdiği kodlardan biri, notta bilinen bir ifade varsa o ifadenin koduyla çelişmiyor ve notta talimat şüphesi yok. Tahmin tarafı bunu `ariza_kodu_tahmin.insan_onayi` kolonunda (CSV'de `True` / `False`) verir; kalite hattı yalnızca bu bayrağa bakar, ayrı bir güven eşiği kullanmaz. Bayrak yoksa (eski biçimli tahmin dosyası) tahmin onaya gider.
- Ham `ariza_kodu` kolonuna tahmin hiçbir zaman yazılmaz. Tahmin `ariza_kodu_tahmin` tablosunda durur, view `ariza_kodu_tamamlanmis` ve `ariza_kodu_kaynagi` (`orijinal` / `tahmin`) kolonlarıyla gösterir.
- Kuyruk raporda "İnsan onayı kuyruğu" başlığıyla listelenir. Durum `tahmin_bekliyor` ise önce tahmin koşulur (`uv run python scripts/predict_codes.py`), `onay_bekliyor` ise bakım mühendisinin kararı beklenir.
- Kodu onaylayan kişi doğru kodu CMMS'e girer; sonraki dışa aktarımda kayıt artık kodlu gelir ve kuyruktan kendiliğinden düşer. Onaylanan not/kod çifti, tahmin modelinin örnek havuzunu büyütür.

## 8. Kalite trendi ve alarmlar

Her koşu (`kosu` tablosu) kayıt sayısını, karantina, işaretli ve düzeltme sayılarını; `kosu_kural` tablosu her kuralın ihlal sayısını, kontrol edilen kayıt sayısını (`payda`) ve oranını saklar. Bulgular ve düzeltmeler de koşu kimliğiyle `kosu_bulgu` ve `kosu_duzeltme` tablolarında durur. Böylece "mükerrer oranı arttı mı" sorusu tek bir sorguyla cevaplanır, rapordaki "Kalite trendi" tablosu da buradan gelir.

Alarmlar elle seçilmiş eşik ya da katsayı kullanmaz. Agent'ın `artis_testi` aracındaki testin aynısı kullanılır:

- **artis**: Bu koşuda ihlali olan her kural için önceki oran, geçmişteki bütün koşuların toplam ihlali bölü toplam kontrol edilen kayıt sayısıdır. Bu oran doğruysa bu koşuda en az bu kadar ihlal görme olasılığı tek yönlü binom testiyle hesaplanır. Aynı koşuda birden çok kural test edildiği için p değerleri Benjamini-Hochberg ile düzeltilir; q < 0,05 ise alarm verilir. Mesajda bu koşunun oranı, önceki oran ve q yazar. Geçmişi olmayan kural için bu alarm hesaplanmaz.
- **yeni_hata_turu**: Geçmiş koşularda hiç görülmemiş bir karantina ihlali çıktı. Hepsi tek alarmda toplanır.
- Doğası gereği dalgalanan kurallar (`acik_is_emri`, ay sonunda kapanmamış iş emirleri) `alarm: false` ile alarm dışında tutulur.

`payda` kolonundan önce yazılmış eski koşularda kontrol edilen kayıt sayısı, o koşunun `kosu` tablosundaki iş emri ya da parça satırı sayısından alınır; kural oranı da zaten bu sayıya bölünerek hesaplanıyordu.

`veri_kontrol.py --sert`, karantina ya da alarm varsa 1 ile çıkar. Zamanlanmış bir işte (cron, Airflow) bu kodla e-posta ya da Teams bildirimi tetiklenebilir.

## 9. Kuralların versiyonlanması ve yeni kural ekleme

- Katalog git'te tutulur; `versiyon` alanı elle artırılır. Her koşu katalog versiyonunu ve içeriğin özetini (sha256, 12 hane) geçmişe yazar. Trend grafiğinde bir sıçrama görüldüğünde, verinin mi yoksa kuralın mı değiştiği bu sayede ayırt edilir.
- Yeni kural eklemek:
  1. `kurallar.yaml`'a bir blok ekle. Örnek:
     ```yaml
     - id: kritik_ekipman_oncelik
       aciklama: A kritiklikteki ekipmanın arızası öncelik 1 olmalı
       tablo: is_emirleri
       tip: sql
       siddet: isaretle
       ele_alis: Tutulur; planlama ekibine bildirilir
       sql: |
         SELECT i._satir, i.is_emri_id AS kayit_id, 'Öncelik ' || i.oncelik AS detay
         FROM is_emirleri i JOIN ekipman e USING (ekipman_id)
         WHERE e.kritiklik = 'A' AND i.is_emri_tipi = 'Arıza' AND i.oncelik <> 1
     ```
  2. `tests/test_veri_kalitesi.py`'ye ihlal eden ve etmeyen birer kayıtla test yaz.
  3. Kuralı önce mevcut verinin tamamında dene: `uv run python scripts/veri_kontrol.py --tam --gecmise-yazma`. Beklenmedik sayıda ihlal çıkıyorsa şiddeti önce `isaretle` olarak başlat; bir iki ay izledikten sonra gerekirse `karantina`ya yükselt.
  4. `versiyon`'u artır, değişikliği gerekçesiyle PR'a yaz.
- Bir kuralın şiddetini değiştirmek analiz sonuçlarını değiştirebilir (karantina kayıt düşürür). Bu yüzden `karantina`ya geçiş, veri sorumlusu ve analiz kullanıcılarıyla birlikte kararlaştırılır.

## 10. Agent'ın cevaplarında kalite bilgisi

- Agent yalnızca view'ları görür; karantinadaki kayıt hiçbir cevaba girmez, düzeltilmiş değerler otomatik kullanılır.
- `v_veri_kalitesi` agent'a açıktır. "Bu ay neden 242 iş emri var" gibi bir soruda agent, karantinadaki kayıtları ve nedenlerini buradan okuyabilir.
- Süre metriklerinde `zaman_tutarsiz` kayıtlar dışarıda kalır; arıza kodu tahmini kullanılan cevaplarda `ariza_kodu_kaynagi = 'tahmin'` olan kayıt sayısı varsayım olarak yazılır.
- Önerilen ek (agent tarafında, bu çalışmada yapılmadı): her cevabın altına "Bu analize karantinadaki N kayıt girmedi; son kalite kontrolü: <tarih>" satırı. Bilgi `v_veri_kalitesi`'nden tek sorguyla alınır.

## 11. Komutlar

```bash
uv run python scripts/ornek_yeni_parti.py
```
Temmuz 2026 için 254 iş emri ve 188 parça satırlık örnek parti üretir; içine 24 bilinçli hata koyar (`data/incoming/2026-07/beklenen_hatalar.json`).

```bash
uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07
```
Partiyi mevcut veriyle birlikte kontrol eder: terminal özeti, `reports/veri_kalitesi_raporu.md`, koşu geçmişi.

```bash
uv run python scripts/veri_kontrol.py --tam
```
Mevcut veritabanının tamamını kontrol eder.

```bash
uv run python scripts/build_db.py --parti data/incoming/2026-07 --cikti data/processed/demo_2026_07.db
```
Partiyi eklenmiş bir analiz kopyası üretir; karantinadakiler view'larda görünmez. `data/raw` ve asıl analiz veritabanı değişmez.

```bash
uv run pytest tests/test_veri_kalitesi.py tests/test_veri_kalitesi_parti.py
```

Örnek partide beklenen sonuç: 254 iş emrinden 12'si ve 2 parça satırı karantinada (3 mükerrer, 1 numara çakışması, 2 bilinmeyen ekipman, 2 negatif duruş, ters zaman, ileri tarih, bozuk tarih biçimi, tanımsız durum), 4 ekip yazımı otomatik düzeltildi, 3 kodu boş arıza onay kuyruğunda, 2 ters zaman ve 1 duruş aşımı işaretli. Geçmişte yalnızca mevcut verinin tam koşusu varken bu parti kontrol edilirse tek alarm `yeni_hata_turu`dur (numara çakışması, bilinmeyen ekipman, negatif duruş gibi tam veride hiç görülmemiş karantina ihlalleri). Mükerrer, ekip yazımı ve kodu boş arıza oranları tam veriden yüksek çıkar ama 254 kayıtta bu fark binom testinde anlamlı değildir, bu yüzden `artis` alarmı çıkmaz. Alarmlar geçmişle karşılaştırılarak hesaplandığı için `--gecmise-yazma` ile yapılan deneme koşusunda alarm hesaplanmaz ve 0 görünür.

## 12. Neden hazır bir araç değil

Great Expectations, Soda Core, dbt tests ve Pandera bu işi yapan olgun araçlar. Yine de YAML + SQL ile başladık:

- **Ölçek ve altyapı.** Veri tek bir SQLite dosyası, ayda birkaç yüz kayıt. dbt bir proje yapısı ve adaptör, Great Expectations bir bağlam ve "data docs" düzeni getirir. Bu boyutta kuracağımız altyapı, kontrol edeceğimiz veriden büyük olur.
- **Karantina ve düzeltme döngüsü.** Bu araçlar "test geçti / kaldı" der. Kayıt bazında karantina, eski ve yeni değeriyle düzeltme kaydı, veri sorumlusu kararı ve bunların view'a uygulanması yine de bizim yazacağımız kısım olurdu. Asıl iş bu döngüde.
- **Okunabilirlik.** Kurallar Türkçe açıklamalı YAML ve düz SQL. Bakım ekibinden veri sorumlusu bir kuralı okuyup anlayabilir. Paket yaklaşık 1.100 satır Python ve tamamı bu repoda.
- **Bağımlılık yok.** Mevcut pyyaml, rich ve sqlite3 yeterli; on-prem kurulumda ek paket onayı gerekmez.

Kural tanımları araçtan bağımsız tutulduğu için geçiş zor değildir: `zorunlu`, `izinli_degerler`, `referans`, `aralik` tipleri dbt'nin `not_null`, `accepted_values`, `relationships` testlerine ve Soda'nın `missing_count`, `invalid_count` kontrollerine bire bir karşılık gelir.

Geçmek mantıklı olur:

- Veri SQLite'tan bir veri ambarına (PostgreSQL, SQL Server, Snowflake) taşınır ve dönüşümler dbt ile yönetilmeye başlanırsa → **dbt tests** (kurallar modellerin yanına taşınır, karantina bir dbt modeli olur).
- Birden çok kaynak sistem (CMMS + SCADA duruş verisi + SAP malzeme) ve onlarca tablo olursa, gözlem paneli ve sahiplik bildirimleri gerekirse → **Soda Core** ya da **Great Expectations**.
- Veri Python içinde DataFrame olarak işleniyorsa (ör. sensör akışları, model girdileri) ve şema doğrulaması kodda gerekiyorsa → **Pandera**.
- Kural sayısı yüzleri bulur, farklı ekipler kendi kurallarını yazar hâle gelirse ortak bir aracın standart dili ve dokümantasyonu kendini öder.
