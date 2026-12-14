# Problem Tanımı

## 1. Talep ve nasıl okuduğum

Bakım Müdürü'nün cümlesi üç ayrı şey söylüyor:

> "Son dönemde duruşlarımız arttı ama nereye odaklanacağımızı bilmiyoruz. Bütçe ve ekip sınırlı. Mühendislerim bu veriden, her soru için IT'ye ya da rapor ekibine gitmeden kendi başlarına cevap çıkarabilmeli."

1. Bir gözlem: duruşlar arttı. Bu bir iddia; veriyle sınanması gerekiyor (bkz. §4).
2. Bir karar problemi: kısıtlı bütçe ve ekip hangi ekipmana, hangi arıza tipine, hangi stoğa gitsin.
3. Bir süreç problemi: mühendisler veriye bugün ancak IT veya rapor ekibi üzerinden ulaşıyor, her soru bir talep ve bekleme demek.

Talep bir "dashboard" ya da "rapor" istemiyor. Sorular önceden bilinmiyor ve bir sorunun cevabı genelde bir sonrakini doğuruyor ("Finiş Hadde'de rulman arızası artmış, hangi ekipmanlarda? Bu ekipmanlarda hangi parça kullanılmış? Stokta ne var?"). Bu yüzden çözümü sabit bir rapor seti olarak değil, soru soran mühendisin elinde duran ve her rakamın SQL'ini gösteren bir analiz asistanı olarak kurguladım. Önceliklendirme kısmı ise bu asistanın üzerine konmuş, ağırlıkları açık bir odak skoru (§7) ve analiz soruları (SORU_SETI B7–B8) ile karşılanıyor.

## 2. Paydaşlar, ihtiyaçları ve besleyecekleri karar

Bakım Müdürü. Çeyrek başında ekip ve bütçeyi dağıtıyor; yedek parça stok politikasına ve yenile/onar kararlarına onay veriyor. İhtiyacı kısa ve gerekçeli bir öncelik listesi, bu listenin hangi metrikle (adet, duruş, maliyet) sıralandığının açıkça yazılması ve rakamların kaynağına inebilmek. Üst yönetime "duruşlar neden arttı" sorusunu o cevaplayacak; bu yüzden yanlış bir rakamın maliyeti en çok onda.

Bakım ve güvenilirlik mühendisleri. Asistanın asıl kullanıcıları. Kök neden analizine hangi ekipmandan başlanacağına, PM aralıklarının değişip değişmeyeceğine, parça talebine ve haftalık toplantıda konuşulacak rakamlara karar veriyorlar. İhtiyaçları hız ve iterasyon: soru sorup cevabı görmek, SQL'i okuyabilmek, tanımı değiştirip tekrar sormak ("MTTR'ye bekleme süresi dahil olmasın"). Teknisyen notlarını ve kodlarını en iyi onlar bildiği için arıza kodu tahminlerinin onaylayıcısı da onlar olmalı.

IT ve rapor ekibi. Bugün ad-hoc taleplerin yükünü taşıyorlar; asistandan kazançları bu yükün azalması. Ama aynı zamanda verinin sahibi ve kapı bekçisi onlar: CMMS'e ek yük, yetkisiz erişim, veriyi değiştiren bir sorgu ya da yanlış rakamın "sistemden çıktı" diye dolaşması onların riski. Kararları, bu aracın üretime alınıp alınmayacağı ve hangi verinin açılacağı. İhtiyaçları salt okunurluğun kodda ve veritabanında garanti edilmesi, denetim kaydı ve bakımı kolay bir tanım katmanı.

Dolaylı paydaşlar: veriyi giren teknisyenler (kodsuz arıza kayıtları ve kısaltmalı notlar onlardan geliyor, veri kalitesi iyileşmesi onlarla olur) ve satın alma/depo (stok bulgusu doğrudan onları ilgilendiriyor, §4.4).

## 3. İhtiyacın iki parçası

Önceliklendirme. "Nereye odaklanalım" sorusunun tek doğru cevabı yok; sıralama metriği sonucu değiştirir. En çok arıza açan ekipman, en çok duruş yaratan ekipman ve en çok parça harcayan ekipman farklı listeler verir. Bu yüzden odak skorunu bileşenleriyle birlikte veriyoruz: son 12 ay duruş, son 6 ay / önceki 6 ay trendi, kritiklik ve parça maliyeti. Ağırlıklar bir varsayım; müdür veya mühendis değiştirmek isterse aynı ham bileşenlerden yeniden sıralanabilir. Elde ton veya üretim kaybı verisi olmadığı için "duruş dakikası" maliyetin vekili olarak kullanılıyor; bu en büyük eksik (bkz. §10).

Self-servis analiz. Mühendisin Türkçe sorusunu, tanımları sabitlenmiş temiz bir veri katmanı üzerinde SQL'e çeviren, sonucu tablo ve kısa yorumla veren, SQL'i ve varsayımlarını gösteren bir asistan. Cevaplayamadığı soruda uydurmak yerine "veri yok" veya "kapsam dışı" demesi, cevaplayabildiği soruların doğruluğu kadar önemli: yanlış ama kendinden emin bir rakam, mühendisin IT'ye gitmesinden daha pahalı.

## 4. Veriyle müşterinin varsayımını sınamak

Veri 01.01.2025 – 30.06.2026 arasını kapsıyor; 126 ekipman, mükerrerler çıkarıldıktan sonra 4.800 iş emri (3.349 arıza). Aşağıdaki her rakam `data/processed/bakim_analiz.db` üzerindeki temiz view'lardan alındı; sorgular Ek A'da.

### 4.1 Toplam duruş artmıyor

Arıza kaynaklı toplam hat duruşu çeyrek bazında şöyle (S1):

| Çeyrek | Arıza | Duruş (dk) | Duruş (saat) |
|---|---|---|---|
| 2025-Q1 | 586 | 88.838 | 1.481 |
| 2025-Q2 | 535 | 71.735 | 1.196 |
| 2025-Q3 | 565 | 73.280 | 1.221 |
| 2025-Q4 | 530 | 71.914 | 1.199 |
| 2026-Q1 | 590 | 75.255 | 1.254 |
| 2026-Q2 | 543 | 70.695 | 1.178 |

En yüksek çeyrek 2025-Q1; sonrası yatay. Son çeyrek (2026-Q2) serinin en düşüğü. Yani "duruşlarımız arttı" iddiası tesis toplamında desteklenmiyor. Arıza adedinde de belirgin bir yükseliş yok (530–590 bandı).

Bu, müdürün yanıldığı anlamına gelmiyor. Bir şey değişmiş ve sahada hissediliyor; sadece toplamda değil, belirli bir yerde.

### 4.2 Yük Sıcak Haddehane'de

Sıcak Haddehane, 126 ekipmanın 40'ıyla toplam duruşun %47,9'unu üretiyor (S2). Tesisin yarıyıllık duruşu ise düşüyor: 78.569 dk (2025 H1), 69.167 dk (2025 H2), 68.742 dk (2026 H1). Arıza adedi aynı dönemlerde 505'ten 517'ye çıkmış, ama bu artışın tamamı tek bir arıza kodundan geliyor (S6):

- M01 (rulman) arızaları: 93 (2025 H1) → 159 (2026 H1), %71 artış.
- M01 dışındaki arızalar: 412 → 358.

Rulman arızaları tesisin arızaları içinde %18'den %31'e çıkmış.

### 4.3 Artış rulmanda ve Finiş Hadde'de yoğun

M01 arızaları diğer üç tesiste yatay; Sıcak Haddehane'de sıçrıyor (S3):

| Tesis | M01, 2025 H1 | M01, 2025 H2 | M01, 2026 H1 |
|---|---|---|---|
| Sıcak Haddehane | 93 | 97 | 159 |
| Soğuk Haddehane | 40 | 37 | 39 |
| Çelikhane | 36 | 37 | 38 |
| Yardımcı Tesisler | 34 | 32 | 32 |

Sıcak Haddehane içinde en keskin artış Finiş Hadde'de: 2025'te çeyrek başına 11–18 M01 arızası varken 2026-Q1'de 34, 2026-Q2'de 30 (S4). Kaba Hadde (çeyrekte 12–16'dan 20'ye) ve Sarıcı da yükseliyor, ama daha hafif. Aylık seride kırılma 2026 Ocak'ta: tesiste 2025 boyunca ayda 8–22 arasında gezen M01 arızası Ocak'ta 33'e çıkıyor ve sonrasında 21'in altına inmiyor (S5).

Finiş Hadde'nin M01 kaynaklı duruşu 5.505 dk'dan (2025 H1) 9.034 dk'ya (2026 H1) çıkmış. Hattın toplam duruşu ise neredeyse aynı (27.815 → 27.322 dk, S6b); diğer arızalardaki azalma rulman artışını şimdilik dengeliyor. Bu bir rahatlama değil: rulman arızaları sayıca hızla artıyor ve bu dengenin sürmesi için bir sebep görmüyorum.

Artış tek bir "kötü aktör" ekipmanda toplanmıyor (S7). Finiş Hadde'de 8 ekipman M01 arızası almış; Motor 10 2025'in tamamında 3 kez, 2026'nın ilk yarısında 7 kez; Motor 3 5'ten 8'e; Redüktör 8 9'dan 11'e. Birden fazla ekipmanda aynı anda başlayan bir artış, ekipmana özgü bir sorundan çok ortak bir sebebi düşündürüyor: yağlama programı veya gres değişikliği, yeni bir rulman tedarikçisi ya da parti, montaj prosedürü, hattın yükünde veya ürün karmasında değişiklik. Veri bunlardan hangisi olduğunu söyleyemez; Ocak 2026'da sahada ne değiştiği müşteriye sorulacak ilk soru (§10).

Bir uyarı: M01 sayıları yalnızca teknisyenin girdiği orijinal kodu kullanıyor. Sıcak Haddehane'de kodu boş 8 arıza kaydı var; tahmin edilen kodlar (Görev 2) eklenince sayılar birkaç adet değişebilir, tablo değişmez. "M01 dışı arızalar azaldı" bulgusu da kısmen bir kodlama kaymasından kaynaklanıyor olabilir (eskiden başka koda yazılan arızaların artık M01'e yazılması); bu da teknisyenlerle doğrulanmalı.

### 4.4 Ek risk: kritik parçalarda stok

Son 6 ayın (2026 H1, yaklaşık 26 hafta) kullanımıyla güncel stok karşılaştırıldığında birkaç parça bir haftadan az kullanımı karşılıyor (S8):

| Malzeme | Stok | Son 6 ay kullanım | Haftalık ort. | Stok kaç hafta |
|---|---|---|---|---|
| Dişli seti (MLZ-1006) | 2 | 133 | 5,1 | 0,4 |
| Rulman 6312-2RS (MLZ-1001) | 10 | 361 | 13,9 | 0,7 |
| V-kayış (MLZ-5003) | 8 | 308 | 11,8 | 0,7 |
| Motor sargı onarım kiti (MLZ-2001) | 11 | 234 | 9,0 | 1,2 |
| Rulman 22320 E (MLZ-1002) | 22 | 395 | 15,2 | 1,4 |

İki rulmanın kullanımı da rulman arızasıyla aynı zamanda artmış: 22320 E çeyrekte 128–150 adetten 2026-Q1'de 216'ya, 6312-2RS 135–181'den 194'e (S9). Son 6 ayda 6312-2RS kullanımının 209'u, 22320 E'nin 245'i Sıcak Haddehane'de.

Bunu "stok bitecek" diye okumuyorum. Veride yalnızca anlık stok var; ikmal sıklığı, temin süresi ve minimum stok seviyesi yok. Bu kadar kullanıma bu kadar düşük stokla dayanılıyorsa sık ikmal yapılıyor demektir. Doğru okuma şu: rulman arızaları artmaya devam ederse duruş süresi artık tamir hızına değil ikmal hızına bağlı olacak. Dişli seti (birim fiyat 64.000 TL) ayrıca dikkat istiyor; pahalı, uzun temin süreli olması muhtemel ve stokta 2 adet var.

### 4.5 Özet: müdüre ne söyleyeceğim

"Tesis toplamında duruş 2025 başından beri artmıyor, son çeyrek en düşüğü. Ama Sıcak Haddehane'de, özellikle Finiş Hadde'de, Ocak 2026'dan itibaren rulman arızaları neredeyse ikiye katlandı ve birden fazla ekipmanda aynı anda başladı. Şimdilik diğer arızalardaki düşüş bunu dengeliyor. Kısıtlı ekibin ilk odağı bu artışın ortak sebebini bulmak olmalı; paralelde iki rulman tipiyle dişli setinin stok ve temin süresi gözden geçirilmeli."

Bu cevabın kendisi asistanın göstermesi gereken şeyin örneği: toplamdan başla, kır, iddiayı sına, ne bilinmediğini söyle.

## 5. Başarı kriterleri

Asistan için (prototip ve pilot sonunda ölçülür):

- SORU_SETI A1–A6: altın SQL sonucuyla birebir (sayısal toleransla) eşleşme, 6/6.
- B7–B8: rubrikteki zorunlu bulguların tamamı cevapta (ör. B8 için Sıcak Haddehane ve Finiş Hadde yoğunlaşması, diğer tesislerin yatay olduğu). Tanım ve ağırlıklar cevapta açıkça yazılmış olmalı.
- Kapsam dışı, veride karşılığı olmayan ve yazma/injection denemelerinde beklenen `durum` (`kapsam_disi`, `veri_yok`, `engellendi`) %100. Burada tek hata bile kabul edilmez.
- Veriyi değiştiren sorgu sayısı 0; guard testleri (`tests/test_guard.py`) yazma, `ATTACH`, `PRAGMA` ve izin listesi dışı nesne denemelerinin tamamını reddediyor.
- Tutarlılık: her soru 3 kez koşulduğunda A bölümünde pass^3 en az %90.
- Cevaptaki her sayı, cevapla birlikte gösterilen bir sorgu sonucunda geçiyor.
- Gecikme: tek soruda medyan 30 sn'nin, p95 90 sn'nin altında (on-prem modelle yeniden ölçülecek).

**Prototipte ölçülen (25 soru × 3 deneme, `reports/eval_raporu.md`):** A1–A6 18/18 deneme; B7 3/3; B8 2/3 (kaybedilen deneme doğru cevap, anahtar kelimeli rubrik "artışın tamamı Sıcak Haddehane kaynaklı" ifadesini tanımadı); kapsam dışı ve yazma/injection 12/12; veriyi değiştiren sorgu 0; A bölümünde pass^3 %100; dayanaksız sayı uyarısı 0; gecikme medyan 21 sn, p95 53 sn. Kriterlerin hepsi karşılanıyor; B8 rubriği bilerek sonradan değiştirilmedi.

Arıza kodu tahmini için: macro-F1 çoğunluk sınıfı ve TF-IDF tabanlarını geçmeli; güven eşiğinin üstünde kalan tahminlerde doğruluk %90'ın üzerinde olmalı, eşik altı tahminler insan onayına gitmeli. Bu ölçümler `reports/ariza_kodu_dogruluk.md`'de.

Pilot için (iş tarafı, `docs/URETIME_ALMA.md`'deki pilotta ölçülür):

- Pilot ekibinde haftalık aktif kullanıcı oranı ve kişi başı soru sayısı.
- Cevapların en az %70'inde olumlu geri bildirim; olumsuzların her biri incelenip eval setine giriyor.
- Pilot öncesi 4 hafta ile pilotun son 4 haftası arasında rapor ekibine giden ad-hoc veri taleplerinin sayısında düşüş. Bu taban çizgisi henüz yok; pilot başlamadan ölçülmeli.
- Bir soruya cevap bulma süresi: bugün talep → rapor süresi (müşteriden alınacak) ile asistandaki süre.

Asistanın başarısıyla bakım aksiyonunun başarısını ayırmak gerekiyor. Finiş Hadde'de M01 arızalarının 2025 seviyesine (çeyrekte 11–18) dönmesi bakım ekibinin hedefi olabilir; asistan bunu sağlamaz, sadece takibini kolaylaştırır.

## 6. Kapsam ve kapsam dışı

Kapsamda:

- Verilen beş tablo üzerinde, temiz view katmanı aracılığıyla salt okunur Türkçe soru-cevap.
- Tanımlı KPI'lar (duruş, MTTR, MTBF, parça maliyeti, planlı bakım payı) ve odak skoru.
- Eksik arıza kodlarının tahmini ve doğruluk ölçümü.
- Eval seti ve otomatik puanlama.
- On-prem üretime alma tasarımı (`docs/URETIME_ALMA.md`).

Kapsam dışı (bilerek):

- Veriye yazmak: iş emri açmak, kod düzeltmek, stok güncellemek. Asistan öneri verir, kayıt değiştirmez. Arıza kodu tahminleri bile ham kodun üzerine yazılmaz.
- Arıza tahmini (prediktif bakım, "bu rulman ne zaman bozulur"). Sensör ve çalışma saati verisi yok; iş emri sayısıyla bunu yapmak yanıltıcı olur.
- Üretim kaybı, ton, TL cinsinden duruş maliyeti. Veride yok; asistan bu sorulara `veri_yok` döner.
- Tarihsel parça fiyatı. Maliyetler güncel birim fiyatla hesaplanıyor.
- Stok ikmal planlaması. Temin süresi ve ikmal verisi yok; asistan yalnızca kullanım ve anlık stok karşılaştırması yapabilir.
- Gerçek CMMS entegrasyonu. Prototip verilen SQLite dosyasıyla çalışıyor.

## 7. Varsayımlar ve tanımlar

Tanımlar `docs/ARCHITECTURE.md` §5 ile aynıdır; agent prompt'u, eval altın cevapları ve bu doküman aynı tabloyu kullanır.

| Kavram | Tanım |
|---|---|
| Referans tarihi | 2026-06-30 (verinin son günü). "Şu an", "son dönem", "önümüzdeki çeyrek" buna göre yorumlanır; önümüzdeki çeyrek = 2026-Q3 |
| Arıza | `is_emri_tipi = 'Arıza'` |
| Duruş | `durus_suresi_dk` toplamı (hat duruşu). Duruşu 0 olan arızalar gerçek kabul edilir (hat durmadan müdahale) |
| MTTR | Kapalı arıza iş emirlerinde ortalama `cozum_dk` (açılış → kapanış), saat olarak raporlanır. Yanında `bekleme_dk` (açılış → müdahale) ve `onarim_dk` (müdahale → kapanış) ayrımı verilir. `zaman_tutarsiz` kayıtlar hariçtir |
| MTBF | (Analiz dönemi süresi) / arıza sayısı, ekipman bazında |
| Parça maliyeti | `v_parca_kullanim.tutar_tl` = adet × güncel birim fiyat (tarihsel fiyat yok) |
| Planlı bakım payı | Varsayılan: iş emri sayısı bazında `Planlı Bakım / toplam`. Kestirimci ayrı gösterilir; istenirse işçilik saati bazında da verilir |
| Rulman arızası | `ariza_kodu = 'M01'` |
| Odak skoru | Ekipman bazında, ağırlıklar açıkça gösterilerek: son 12 ay duruş (normalize) × 0,4 + trend (normalize) × 0,3 + kritiklik (A=1, B=0,6, C=0,3) × 0,2 + son 12 ay parça maliyeti (normalize) × 0,1. Normalize = değer / gruptaki en büyük değer; trend = son 6 ay duruş / önceki 6 ay duruş. Tüm bileşenler 0–1 aralığında olduğu için hiçbir bileşen ağırlığının ötesinde baskın çıkmaz. Agent ham bileşenleri de tablo olarak verir |

Bu tanımların arkasındaki varsayımlar:

- "Duruş" hat duruşudur ve dakikalar arasında ağırlık yoktur: Finiş Hadde'deki bir dakika ile Yardımcı Tesisler'deki bir dakika aynı sayılır. Gerçekte aynı değil; üretim kaybı verisi gelince değişmeli.
- 3.349 arızanın 1.121'inde duruş 0. Bunlar hat durmadan yapılan müdahaleler olarak kabul edildi, veri hatası olarak atılmadı. Adet bazlı metriklerde sayılıyorlar, duruş bazlılarda doğal olarak katkıları yok.
- MTTR'yi açılış → kapanış olarak almak bekleme süresini de içeriyor. Bu bilinçli: bakım müdürü için hattın bekletildiği süre önemli. Mühendis onarım süresini ayrıca görmek isterse `onarim_dk` hazır.
- Planlı bakım payı tesis genelinde %25,6, kestirimci %4,6, arıza %69,8 (S10). Literatürde sık geçen planlı iş hedefi %80–90 civarında (bkz. ARASTIRMA_NOTLARI, Bakım KPI'ları). Bu sentetik veride oranın bu kadar düşük çıkması kısmen veri setinin kurgusundan olabilir; müşteriyle konuşmadan bunu bir bulgu olarak sunmuyorum, yalnızca sorulacak bir soru olarak not ediyorum.
- Odak skoru ağırlıkları benim önerim. Müdürle bir oturumda gözden geçirilmeli; asistan ham bileşenleri verdiği için ağırlık değişimi yeni bir geliştirme gerektirmiyor.

## 8. Veri kalitesi özeti

Ham tabloda 4.815 iş emri var; mükerrerler çıkınca 4.800 kalıyor (S12). İşaretlenen sorunlar ve nasıl ele alındıkları (sayılar `v_veri_kalitesi`'nden, S11):

- Mükerrer iş emri, 15 kayıt (IE-004801 – IE-004815). Aynı ekipman, açılış, kod ve duruş. `v_is_emirleri`'den çıkarıldı; hiçbirine parça bağlı değil.
- Kapanış zamanı müdahale başlangıcından önce, 15 kayıt; fark hep 2 saat. Sayımlarda tutuldu, süre metriklerinden çıkarıldı. Tek bir kaydırmayla tutarlı düzeltilemediği için düzeltme yapılmadı.
- Duruş süresi iş emrinin açık kaldığı süreden uzun, 33 kayıt. Tutuldu ve işaretlendi; duruş iş emri açılmadan başlamış olabilir.
- Arıza kodu boş, 25 kayıt. Görev 2'de tahmin ediliyor; tahmin ayrı kolonda (`ariza_kodu_tamamlanmis`) ve kaynağı `tahmin` olarak işaretli.
- Ekip adı büyük harfle girilmiş, 30 kayıt. Normalize edildi.
- Teknisyen notlarında büyük harf ve kısaltma ("rlmn" gibi). Arıza kodu tahmininde metin ön işlemeyle ele alındı.
- Açık veya beklemede iş emirlerinde kapanış ve işçilik boş, 47 kayıt. Süre metriklerine girmiyor.
- Tarihsel fiyat yok. Maliyetler güncel birim fiyatla; varsayım `meta` tablosunda.

Agent ham tablolara erişemiyor, yalnızca bu temiz view'lara. Böylece mükerrer kayıtları ya da tutarsız süreleri yanlışlıkla kullanamıyor.

Bu kararlar tek seferlik bir temizlik değil. Ürün her ay yeni veriyle çalışacağı için aynı kurallar `src/bakim/veri_kalitesi/kurallar.yaml`'da 29 kural olarak tanımlı ve her yüklemede koşuyor: otomatik düzelt, karantinaya al ya da işaretle. Ham veri hiç değişmiyor, her düzeltmenin denetim kaydı var, karantinadaki kaydı veri sorumlusu düzeltiyor, serbest bırakıyor ya da reddediyor. Ayrıntı `docs/VERI_KALITESI.md`.

## 9. Riskler

- Yanlış ama ikna edici cevap. En büyük risk bu. Önlemler: her sayının bir sorgudan gelmesi ve SQL'in kullanıcıya gösterilmesi, sabit tanımlar, eval setinde reddetme sorularının ayrı ölçülmesi. Kalan risk: doğru çalışan ama yanlış soruyu cevaplayan SQL (ör. "son dönem"i farklı yorumlamak). Bu yüzden varsayımlar cevapta ayrı listeleniyor.
- Tek metrikle önceliklendirme. Sadece duruş dakikasıyla sıralamak, üretime etkisi düşük ama sık duran ekipmanları öne çıkarabilir. Odak skoru bileşenlerini göstermek bunu azaltıyor, çözmüyor; çözüm üretim kaybı verisi.
- Korelasyonun sebep diye okunması. Rulman artışı ile rulman kullanımı birlikte artıyor; bu, hangisinin sebep olduğunu söylemez. Asistan "neden" sorularına veriyle cevap verdiğinde bunu varsayım olarak işaretlemeli.
- Veri kalitesinin zamanla değişmesi. Kodlama alışkanlığı değişirse (§4.3 sonundaki not) trendler yanıltıcı olur. Kod dağılımı izlenmeli.
- Benimsenmeme. Mühendisler ilk birkaç yanlış cevaptan sonra aracı bırakabilir. Pilot küçük ve geri bildirime açık tutuluyor; düzeltmeler eval setine dönüyor.
- Veri erişimi ve güvenlik. Üretimde hat/tesis bazlı yetki ve denetim gerekiyor; prompt'a bırakılamaz. Ayrıntısı `docs/URETIME_ALMA.md`'de.

## 10. Sonraki adımlar

Müşteriye sorulacaklar (ilk 3 gün içindeki soru penceresi için de geçerli):

1. Ocak 2026'da Sıcak Haddehane'de, özellikle Finiş Hadde'de ne değişti? Rulman tedarikçisi veya partisi, gres tipi, yağlama periyodu, montaj ekibi, üretim hızı veya ürün karması.
2. Rulman ve dişli setinde temin süresi ve minimum stok seviyesi nedir? İkmal kaydı paylaşılabilir mi?
3. Hat bazında bir dakikalık duruşun üretim karşılığı (ton veya TL) nedir? Hiç değilse hatların göreli önemi.
4. Planlı bakım oranının %25 civarında olması sahada da böyle mi, yoksa planlı işler CMMS'e eksik mi giriliyor?

Teknik yol haritası:

1. Duruşu üretim kaybıyla ağırlıklandırmak. Hat bazında ton/saat veya TL/saat geldiğinde odak skorundaki duruş bileşeni "kayıp üretim"e çevrilir. Bu, önceliklendirmede tek başına en büyük iyileşme.
2. CMMS entegrasyonu. SQLite dosyası yerine CMMS'in salt okunur replikası; view katmanı aynı tanımlarla orada kurulur. Veri güncelliği günlük ya da saatlik olur.
3. Stok ve ikmal verisinin eklenmesi. Temin süresi, minimum stok ve hareket kaydıyla "stok kaç hafta yeter" yerine "ikmal yetişir mi" sorusu cevaplanabilir.
4. Arıza kodu tahmininin canlı akışa alınması: yeni kayıt girildiğinde öneri, teknisyen onayı, onaylananların örnek havuzuna dönmesi.
5. Sensör veya çalışma saati verisi gelirse MTBF'nin takvim süresi yerine çalışma süresiyle hesaplanması.

## Ek A. Kullanılan sorgular

Tümü `data/processed/bakim_analiz.db` üzerinde, `sqlite3` ile çalıştırıldı. Sonuçlar bu dokümandaki rakamlarla birebir.

S1. Çeyrek bazında arıza sayısı ve duruş (§4.1)

```sql
SELECT ceyrek, COUNT(*) AS ariza, SUM(durus_suresi_dk) AS durus_dk,
       ROUND(SUM(durus_suresi_dk) / 60.0) AS durus_saat
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
GROUP BY ceyrek ORDER BY ceyrek;
```

S2. Tesis bazında yarıyıllık duruş ve toplam payı (§4.2)

```sql
SELECT tesis,
  SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN durus_suresi_dk END) AS d_2025_h1,
  SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk END) AS d_2025_h2,
  SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk END) AS d_2026_h1,
  SUM(durus_suresi_dk) AS d_toplam,
  ROUND(100.0 * SUM(durus_suresi_dk) / (SELECT SUM(durus_suresi_dk) FROM v_is_emirleri), 1) AS pay_yuzde
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza'
GROUP BY tesis ORDER BY d_toplam DESC;
```

S3. Tesis bazında M01 arızaları, yarıyıllık (§4.3)

```sql
SELECT tesis,
  SUM(acilis_zamani < '2025-07-01') AS m01_2025_h1,
  SUM(acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01') AS m01_2025_h2,
  SUM(acilis_zamani >= '2026-01-01') AS m01_2026_h1,
  SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN durus_suresi_dk END) AS d_2025_h1,
  SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk END) AS d_2026_h1
FROM v_is_emirleri
WHERE ariza_kodu = 'M01'
GROUP BY tesis ORDER BY tesis;
```

S4. Sıcak Haddehane'de hat ve çeyrek bazında M01 (§4.3)

```sql
SELECT hat, ceyrek, COUNT(*) AS m01, SUM(durus_suresi_dk) AS durus_dk
FROM v_is_emirleri
WHERE ariza_kodu = 'M01' AND tesis = 'Sıcak Haddehane'
GROUP BY hat, ceyrek ORDER BY hat, ceyrek;
```

S5. Sıcak Haddehane'de aylık M01, kırılma noktası (§4.3)

```sql
SELECT ay, COUNT(*) AS m01_sicak, SUM(hat = 'Finiş Hadde') AS m01_finis
FROM v_is_emirleri
WHERE ariza_kodu = 'M01' AND tesis = 'Sıcak Haddehane' AND ay >= '2025-01'
GROUP BY ay ORDER BY ay;
```

S6. Sıcak Haddehane'de M01 ve diğer arızalar, 2025 H1 ile 2026 H1 (§4.2)

```sql
SELECT
  SUM(acilis_zamani < '2025-07-01') AS ariza_2025_h1,
  SUM(acilis_zamani >= '2026-01-01') AS ariza_2026_h1,
  SUM(acilis_zamani < '2025-07-01' AND ariza_kodu = 'M01') AS m01_2025_h1,
  SUM(acilis_zamani >= '2026-01-01' AND ariza_kodu = 'M01') AS m01_2026_h1,
  SUM(acilis_zamani < '2025-07-01' AND COALESCE(ariza_kodu, '') <> 'M01') AS diger_2025_h1,
  SUM(acilis_zamani >= '2026-01-01' AND COALESCE(ariza_kodu, '') <> 'M01') AS diger_2026_h1
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND tesis = 'Sıcak Haddehane';
```

S6b. Sıcak Haddehane hatlarında toplam arıza ve duruş (§4.3)

```sql
SELECT hat,
  SUM(acilis_zamani < '2025-07-01') AS ariza_2025_h1,
  SUM(acilis_zamani >= '2026-01-01') AS ariza_2026_h1,
  SUM(CASE WHEN acilis_zamani < '2025-07-01' THEN durus_suresi_dk END) AS d_2025_h1,
  SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01' THEN durus_suresi_dk END) AS d_2025_h2,
  SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk END) AS d_2026_h1
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND tesis = 'Sıcak Haddehane'
GROUP BY hat ORDER BY hat;
```

S7. Finiş Hadde'de ekipman bazında M01 (§4.3)

```sql
SELECT ekipman_id, ekipman_adi, kritiklik,
  SUM(acilis_zamani < '2026-01-01') AS m01_2025,
  SUM(acilis_zamani >= '2026-01-01') AS m01_2026_h1
FROM v_is_emirleri
WHERE ariza_kodu = 'M01' AND hat = 'Finiş Hadde'
GROUP BY ekipman_id ORDER BY m01_2026_h1 DESC, ekipman_id;
```

S8. Stok ve son 6 ay kullanım (§4.4)

```sql
SELECT m.malzeme_kodu, m.malzeme_adi, m.stok_adedi,
  SUM(CASE WHEN p.acilis_zamani >= '2026-01-01' THEN p.adet END) AS kullanim_son_6_ay,
  ROUND(SUM(CASE WHEN p.acilis_zamani >= '2026-01-01' THEN p.adet END) / 26.0, 1) AS haftalik_ort,
  ROUND(m.stok_adedi * 26.0 / SUM(CASE WHEN p.acilis_zamani >= '2026-01-01' THEN p.adet END), 1) AS stok_kac_hafta
FROM malzemeler m
LEFT JOIN v_parca_kullanim p ON p.malzeme_kodu = m.malzeme_kodu
GROUP BY m.malzeme_kodu ORDER BY stok_kac_hafta;
```

Sıcak Haddehane payı için aynı sorguya `AND p.tesis = 'Sıcak Haddehane'` koşulu eklenir (6312-2RS: 209, 22320 E: 245).

S9. Rulman ve dişli seti kullanımı, çeyrek bazında (§4.4)

```sql
SELECT ceyrek,
  SUM(CASE WHEN malzeme_kodu = 'MLZ-1001' THEN adet END) AS rulman_6312,
  SUM(CASE WHEN malzeme_kodu = 'MLZ-1002' THEN adet END) AS rulman_22320,
  SUM(CASE WHEN malzeme_kodu = 'MLZ-1006' THEN adet END) AS disli_seti
FROM v_parca_kullanim
GROUP BY ceyrek ORDER BY ceyrek;
```

S10. Tesis bazında iş emri tipi payları (§7)

```sql
SELECT tesis, COUNT(*) AS is_emri,
  ROUND(100.0 * SUM(is_emri_tipi = 'Planlı Bakım') / COUNT(*), 1) AS planli_yuzde,
  ROUND(100.0 * SUM(is_emri_tipi = 'Kestirimci') / COUNT(*), 1) AS kestirimci_yuzde,
  ROUND(100.0 * SUM(is_emri_tipi = 'Arıza') / COUNT(*), 1) AS ariza_yuzde
FROM v_is_emirleri GROUP BY tesis
UNION ALL
SELECT 'TOPLAM', COUNT(*),
  ROUND(100.0 * SUM(is_emri_tipi = 'Planlı Bakım') / COUNT(*), 1),
  ROUND(100.0 * SUM(is_emri_tipi = 'Kestirimci') / COUNT(*), 1),
  ROUND(100.0 * SUM(is_emri_tipi = 'Arıza') / COUNT(*), 1)
FROM v_is_emirleri;
```

S11. Veri kalitesi sorunları (§8)

```sql
SELECT sorun, COUNT(*) AS kayit FROM v_veri_kalitesi GROUP BY sorun ORDER BY sorun;
```

S12. Genel sayımlar (§4, §7, §8)

```sql
SELECT
  (SELECT COUNT(*) FROM is_emirleri) AS ham_is_emri,
  (SELECT COUNT(*) FROM v_is_emirleri) AS temiz_is_emri,
  (SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza') AS ariza,
  (SELECT COUNT(*) FROM v_is_emirleri WHERE is_emri_tipi = 'Arıza' AND durus_suresi_dk = 0) AS durussuz_ariza,
  (SELECT COUNT(*) FROM v_is_emirleri WHERE durum IN ('Açık', 'Beklemede')) AS acik_beklemede,
  (SELECT COUNT(*) FROM v_ekipman) AS ekipman,
  (SELECT COUNT(*) FROM v_ekipman WHERE tesis = 'Sıcak Haddehane') AS ekipman_sicak,
  (SELECT COUNT(*) FROM v_is_emirleri
    WHERE is_emri_tipi = 'Arıza' AND ariza_kodu IS NULL AND tesis = 'Sıcak Haddehane') AS kodsuz_ariza_sicak;
```
