# Bakım Analiz Asistanı

Çelik tesisindeki bakım mühendisleri için yazdığım bir analiz asistanı. Türkçe soru soruyorsunuz, asistan bakım veritabanını sorgulayıp cevap veriyor. Her cevabın altında çalıştırdığı SQL'ler, kullandığı tanımlar ve yaptığı varsayımlar da görünüyor; yani rakamın nereden geldiğini kontrol edebiliyorsunuz. Veritabanına yazamıyor.

Bakım Müdürü'nün talebi kısaca şuydu: duruşlar artmış gibi görünüyor, kaynak kısıtlı, mühendisler her soru için IT'ye rapor talebi açmasın. Repoda problem tanımı, çalışan prototip, eksik arıza kodlarının tahmini, eval ve şirket içinde canlıya alma planı var.

Canlı demo: https://kolac-analysis-test.streamlit.app/ (şifre `Admin123!`). Giriş yapıp kendi sorunuzu deneyebilirsiniz. Şifre değerlendirme kolaylığı için burada açık; erişim kontrolü sayılmaz. Maliyeti asıl sınırlayan günlük soru kotası, soru başına sorgu ve token sınırları ve sağlayıcıdaki harcama sınırı.

## Nereye bakmalı

| Case'te istenen | Dosya |
|---|---|
| Problem tanımı | [docs/PROBLEM_TANIMI.md](docs/PROBLEM_TANIMI.md) |
| Mimari ve tasarım kararları | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Görev 1: bakım analiz agent'ı | [src/bakim/agent/](src/bakim/agent/), [src/bakim/guard.py](src/bakim/guard.py) |
| Soru setinin cevapları ve SQL'leri | [reports/soru_seti_cevaplari.md](reports/soru_seti_cevaplari.md) |
| Görev 2: eksik arıza kodu tahmini | [outputs/ariza_kodu_tahminleri.csv](outputs/ariza_kodu_tahminleri.csv), [reports/ariza_kodu_dogruluk.md](reports/ariza_kodu_dogruluk.md) |
| Görev 3: eval | [eval/sorular.yaml](eval/sorular.yaml), [reports/eval_raporu.md](reports/eval_raporu.md) |
| Şirket içinde canlıya alma (açık model) | [docs/URETIME_ALMA.md](docs/URETIME_ALMA.md) |
| Aylık veri için kalite kontrolü | [docs/VERI_KALITESI.md](docs/VERI_KALITESI.md) |
| Kodun dosya dosya anlatımı | [docs/KOD_REHBERI.md](docs/KOD_REHBERI.md) |
| Kararların ve alternatiflerin özeti | [docs/karar_dosyasi.html](docs/karar_dosyasi.html) (tarayıcıda açın, demoda da var) |

## Sonuçlar

Veriye ilk baktığımda beklediğimden farklı bir tablo çıktı. Toplam duruş artmıyor, en kötü çeyrek 2025'in ilk çeyreği. Ama bazı hatlarda duruş gerçekten artmış: önceki yarıyıla göre Finiş Hadde'de %14, Tavlama ve Vinçler'de %31. En belirgin değişim rulmanda: Sıcak Haddehane'de rulman arızaları Ocak 2026'dan itibaren neredeyse iki katına çıkmış. Artış en çok Finiş Hadde'de, ama tesisin bütün hatlarında var; diğer tesislerde yatay. Aynı dönemde planlı bakımda gres kullanımı yarıya inmiş. Bu düşüş bütün tesislerde olduğu için sebep değil, müşteriye götüreceğim ilk hipotez. Ayrıntısı problem tanımında.

Agent'ı üç soru setiyle ölçtüm; model Gemini 3.1 Flash-Lite (reasoning medium), her soru üç kez soruldu. 25 soruluk ana sette (case'teki sorular, benim eklediğim mühendis soruları, kapsam dışı sorular, veriyi silmeye çalışan istekler, belirsiz sorular) 75 denemenin 73'ü geçti; kalan iki deneme B7'de seçilen ekipmanların duruş rakamını vermeyen ve B8'de diğer tesislerin yatay olduğunu söylemeyen eksik cevaplar. Benim yazdığım 12 zor analiz sorusunda 36 denemenin 34'ü geçti; kalan ikisi L09'da artışı yarıyıl rakamıyla göstermeyen cevaplar. Bu iki set koddaki kaynaksız sabitleri kaldırdıktan sonra yeniden koşuldu (önceki koşu 74/75 ve 33/36). Geliştirirken hiç görmediğim 13 soruluk kör sette 39 denemenin 32'si geçti: kalanların çoğu istenen bir rakamı vermeyen eksik cevap, biri yanlış önceliklendirme (arıza kodu yerine kategori seçti), biri de doğru cevabı puanlayıcının kaçırması. Sabitleri kaldırdıktan sonra aynı kör seti aynı puanlayıcıyla yeniden koştum: 39'da 35. Kalan dördü yine eksik cevap (genel seyri artış diye sunma, bir payı ya da sayıyı rakamla vermeme) ve bir puanlayıcı kaçırması; sorular artık açılmış olduğu için bunu kör ölçüm değil, aynı sorularda tekrar ölçüm sayıyorum. Soru başına maliyet ~0,007–0,010 $, ortalama süre 4–6 saniye. Ölçüm sırasında puanlayıcıya iki genel düzeltme ekledim (Türkçe olumsuzluk ekleri ve "4 saat 33 dakika" gibi süre ifadeleri) ve bütün koşuları aynı puanlayıcıyla yeniden puanladım; kör setin rubriklerine dokunmadım.

Case'teki soru setinin (SORU_SETI A ve B) sonuçları, her soru üç kez soruldu. Cevapların tamamı, varsayımları ve SQL'leri [reports/soru_seti_cevaplari.md](reports/soru_seti_cevaplari.md)'de.

| Soru | Agent'ın cevabı (özet) | Geçen deneme |
|---|---|---|
| A1. 2025'te Sıcak Haddehane'de en çok duruşa yol açan 5 ekipman | Finiş Hadde Redüktör 4 (9.187 dk), Kaba Hadde Pompa 7 (7.856), Finiş Hadde Rulo 2 (7.473), Tav Fırını Motor 8 (6.824), Finiş Hadde Valf 5 (6.068) | 3/3 |
| A2. A kritiklikteki pompaların MTTR'si | 8,83 saat | 3/3 |
| A3. 2026-Q1'de parça maliyeti en yüksek 5 ekipman | Sarıcı Motor 3 (997.600 TL), Finiş Hadde Rulo 2 (957.430), Kaba Hadde Pompa 7 (709.700), Finiş Hadde Redüktör 8 (695.500), Tavlama Rulo 4 (627.600) | 3/3 |
| A4. Açık/bekleyen arıza iş emirlerinin kritikliğe göre dağılımı | 33 iş emri: A 11, B 17, C 5 | 3/3 |
| A5. 2025'te arıza kategorilerine göre toplam duruş | Mekanik 199.874 dk, Elektrik 70.253, Hidrolik 22.264, Otomasyon 11.017 | 3/3 |
| A6. Tesis bazında planlı bakım payı | Çelikhane %28,71, Soğuk Haddehane %28,46, Yardımcı Tesisler %27,83, Sıcak Haddehane %21,89 | 3/3 |
| B7. Sıcak Haddehane'de hangi 3 ekipmana odaklanalım, neden? | Finiş Hadde Redüktör 4, Finiş Hadde Rulo 2, Finiş Hadde Redüktör 8; seçim kuralı: son 12 ay duruşunda ilk 3. Duruşu rulman (M01) ve titreşim (M03) sürüklüyor; tesis genelinde anlamlı artış yok | 2/3 (kalan denemede duruş rakamları eksik) |
| B8. Rulman arızaları artıyor mu, nerede yoğunlaşıyor? | Evet, 2026'da arttı; artış Sıcak Haddehane'de, en çok Finiş Hadde'de; diğer tesisler yatay | 2/3 (kalan denemede "diğer tesisler yatay" bulgusu eksik) |

B7'yi ("Sıcak Haddehane'de duruşu azaltmak için hangi 3 ekipmana odaklanalım?") ölçümden sonra iki kez değiştirdim. İlk sürümde agent bir odak skoru hesaplıyordu: 0,4 duruş + 0,3 trend + 0,2 kritiklik (A=1, B=0,6, C=0,3) + 0,1 parça maliyeti. Bu ağırlıkların ve kritiklik puanlarının bir kaynağı yoktu, onları ben seçmiştim. Ağırlıkları 170 makul biçimde değiştirince aynı ilk 3 yalnız 45'inde çıkıyordu; yani cevabı veri değil benim seçtiğim sayılar belirliyordu. Skorun en sağlam diye öne çıkardığı Kaba Hadde Pompa 7 ham duruşta 7. sırada; onu ilk 3'e taşıyan kritiklik puanı ve ağırlıklardı. Bu yüzden skoru kaldırdım. Şimdi `odak_adaylari` aracı ekipman başına yalnızca ölçülen olguları veriyor: son 12 ay duruş ve tesisteki payı, arıza sayısı, son 6 ay ile önceki 6 ay duruşu ve değişimi, kritiklik harfi, parça maliyeti; duruşa ve artışa göre sıraları. Seçimi model yapıyor ve uyguladığı kuralı cevapta ve varsayımlarda yazıyor; arıza kodu kırılımı ya da artış testi yapmazsa veya seçim kuralını cevap metnine yazmazsa cevap bir kez geri çevriliyor. Artış testi seçilen üçlüye değil bütün adaylara uygulanıyor; önce bakıp sonra test etmek "anlamlı" iddiasını şişirirdi. Altın cevap da formülsüz: en çok duruşa yol açan ekipman (Finiş Hadde Redüktör 4) atlanmamalı, üç ekipmanın hepsi son 12 ay duruşta ya da son 6 aydaki artışta ilk 3'ten seçilmeli (3, sorunun istediği sayı), seçim kuralı ve kırılım dayanağı yazılmalı. Kör set bu değişiklikten önce açılmıştı, bu yüzden bu değişiklik için kör ölçüm iddia etmiyorum.

Şirket içi açık modeli de aynı setlerde denedim: qwen3:14b ana sette 25'te 21, zor analiz sorularında 12'de 5 geçti, soru başına ~46 saniye sürdü ve bir cevapta stoğun yetmeyeceği hâlde yeteceğini söyledi. Bu yüzden prototipin varsayılan modeli Gemini. Kod sağlayıcıya bağlı değil: `.env`'e `LLM_URL` ve `LLM_MODEL` yazınca aynı agent kod değişmeden şirket içindeki uca (vLLM, Ollama) gidiyor; ama aday model ancak aynı eval kapısını geçerse devreye girer ([docs/URETIME_ALMA.md](docs/URETIME_ALMA.md)).

Aşağıdaki üç paragraf ilk sürümün (yalnız serbest SQL, `gemini-3.8-flash`) geçmişi; o sürümde ana set 74/75 geçmişti, soru başına ~0,027 $ ve ~22 saniye sürüyordu. İlk koşu da 75/75 geçmişti, ama loglarda 14 SQL hatası vardı. Model, sonuca "Toplam" satırı eklemek için SQLite'ın desteklemediği kalıplar deniyor, hata alınca da düzeltip yeniden deniyordu. Prompt'a doğru kalıbı ekledim, sayı kontrolünün yılları rakam sanmasını da düzelttim. Yeniden koşunca SQL hatası sıfıra indi ve ortalama süre 35 saniyeden 22'ye düştü. İki rapor da repoda: [önce](reports/eval_raporu_iyilestirme_oncesi.md), [sonra](reports/eval_raporu.md).

Canlı demoyu denerken basit bir "ilk 5 ekipman" sorusunun 4 sorgu ve 32 saniye sürdüğünü gördüm. Cevap ilk sorguda hazırdı. Model aynı sorguyu pay eklemek için yeniden yazıyor, dokümanda zaten yazan bir bilgiyi de sorgulayarak kontrol ediyordu. Prompt'a liste ve sıralama sorularında tek sorgunun yettiğini yazdım. Maliyet yüzünden bu sefer tam eval yerine 8 soruyu birer kez koştum: 7 basit soruda ortalama adım 3,2'den 1,7'ye, süre 21 saniyeden 14'e, token 32 binden 19,5 bine indi. Analiz sorusu B7 yine 4 sorgu attı ve geçti, yani derin analiz kısalmadı. Rapor: [reports/eval_raporu_tek_sorgu_kurali.md](reports/eval_raporu_tek_sorgu_kurali.md).

Arıza kodu tahmininde, rastgele bölünmüş testte basit bir TF-IDF modeli bile %100 çıkıyordu. Sebebi notların az sayıda kalıp cümleden üretilmiş olması: model ezberliyordu. Aynı cümlenin hem eğitimde hem testte olmaması için gruplu doğrulama yaptım. Bu şekilde ölçünce macro-F1 TF-IDF'te 0,80, benzer geçmiş notları örnek veren LLM'de 1,00 çıktı. 25 eksik kodu model kendisi çıkardı ve her biri için hangi ipucuna dayandığını yazdı. Güven formülü ya da eşik yok; kayıt yalnızca mantıksal bir sorun varsa (ekibin hiç girmediği kod, notta talimat) insana gidiyor.

Sunumdan önce kodu ve dokümanları şüpheci bir gözle baştan okudum, birkaç soruyu da canlı modele yeniden sordum. Dört şey çıktı ve dördünü de düzelttim. SQL guard'ında bir CTE gölgeleme açığı vardı (aşağıda "Nasıl çalışıyor"da). "Finiş Hadde'de rulman neden arttı" sorusunda agent gres düşüşünü kesin sebep diye sundu; prompt'a korelasyonu sebep diye sunmama kuralı ekledim, şimdi bulguyu doğrulanması gereken hipotez olarak yazıp sahaya sorulacak soruyu ekliyor. Aynı soru 8 adım sınırına takılıyordu; sınırı 10'a çıkardım ve analiz sorularında sorguları birleştirmesini istedim. B8 7 sorgu atıyor ve iki sayıyı kafadan topladığı için dayanak uyarısı çıkıyordu; kafadan hesap yasağını netleştirdim. Bu değişikliklerden sonra etkilenen 9 soruyu birer kez koştum: 9/9 geçti, B8 4 sorguya, 34 saniyeye ve 45 bin tokene indi, dayanak uyarısı çıkmadı. Tek deneme olduğu için bunu tam eval yerine koymuyorum; manşetteki 74/75 bu kurallardan önceki prompt'a ait. Rapor: [reports/eval_raporu_inceleme_sonrasi_alt_kume.md](reports/eval_raporu_inceleme_sonrasi_alt_kume.md).

`uv run pytest` 482 test koşuyor, LLM gerektirmiyor ve 25 saniye kadar sürüyor. Bunların 167'si SQL güvenliği için: 54 saldırı hem AST'de hem gerçek bağlantıda, 20 saldırı yalnızca authorizer'da deneniyor, 14 meşru sorgunun ve eval'deki bütün altın SQL'lerin de çalıştığı kontrol ediliyor.

Sunumdan önce repo bağımsız bir güvenlik taramasından da geçti: 21 bulgu (3 yüksek, 8 orta, 7 düşük, 3 bilgi). Prototipte düzeltilebilenlerin hepsini düzelttim ve test ekledim; yalnızca üretimi ilgilendirenleri [docs/URETIME_ALMA.md](docs/URETIME_ALMA.md)'ye işledim. Bulgu bazında durum: [reports/guvenlik_taramasi.md](reports/guvenlik_taramasi.md).

## Kurulum

Python 3.12 ve [uv](https://docs.astral.sh/uv/) gerekiyor.

```bash
uv sync
cp .env.example .env
uv run python scripts/build_db.py
```

`.env` dosyasına `GEMINI_API_KEY` girin; model varsayılan olarak `gemini-3.1-flash-lite`, `GEMINI_MODEL` ile değiştirilebilir. Şirket içi bir modelle çalıştırmak için `LLM_URL`, `LLM_MODEL` ve gerekiyorsa `LLM_API_KEY` yeterli; `LLM_URL` tanımlıysa Gemini ayarları kullanılmaz (örnekler `.env.example`'da). `build_db.py` ham `data/raw/bakim.db`'den analiz veritabanını üretir; ham dosyaya dokunmaz.

| Komut | Ne yapar |
|---|---|
| `uv run bakim "Sıcak Haddehane'de 2025'te en çok duruşa yol açan 5 ekipman?"` | Komut satırından soru sorar; argümansız çalıştırılırsa sohbet moduna geçer |
| `uv run streamlit run src/bakim/ui/app.py` | Web arayüzü. Anahtar yoksa ya da `BAKIM_UI_MOCK=1` verilirse demo modunda açılır |
| `uv run python scripts/predict_codes.py` | Arıza kodu tahmini ve doğruluk raporu. Cevaplar önbellekte, `--llm-yok` ile anahtarsız çalışır |
| `uv run python -m eval.run --k 3` | Eval'i koşar, `reports/` altındaki raporları yeniden üretir |
| `uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07` | Örnek Temmuz partisini kalite kontrolünden geçirir |
| `uv run pytest` | Testler |

## Nasıl çalışıyor

```mermaid
flowchart LR
    U[Bakım mühendisi] --> UI[Streamlit / CLI]
    UI --> AG[Agent döngüsü]
    AG <--> LLM[LLM<br/>OpenAI-uyumlu API]
    AG --> G[SQL Guard<br/>sqlglot + authorizer]
    G --> DB[(bakim_analiz.db<br/>salt okunur)]
    RAW[(bakim.db ham)] -->|build_db.py| DB
    PRED[Arıza kodu tahmini] -->|tahmin CSV| DB
    EV[Eval koşucusu] --> AG
```

Agent, LangChain gibi bir çerçeve kullanmadan yazıldı. Döngünün kendisi yaklaşık 400 satır; araçlar, dayanak kontrolü ve prompt ile birlikte agent paketi yaklaşık 1.160, hesap araçlarının durduğu semantik paket yaklaşık 730 satır. Modelin yedi aracı var: sık sorulan hesaplar için test edilmiş beş araç (`metrik_hesapla`, `artis_testi`, `odak_adaylari`, `stok_durumu`, `varlik_bul`), bunların karşılamadığı sorular için guard'lı serbest SQL (`sql_calistir`) ve cevabı veren `sonuc_ver`. Hangi aracı hangi sırayla çağıracağına model karar veriyor; her araç çalıştırdığı SQL'i aynı guard'dan geçirip adım olarak gösteriyor. En fazla 10 adımda cevaba ulaşması gerekiyor. Ayrıntılar [ARCHITECTURE.md](docs/ARCHITECTURE.md)'de; en çok üzerinde durduğum birkaç karar:

Model ham tablolara değil, temiz bir view katmanına bakıyor. Mükerrer kayıtlar, tutarsız saatler ve farklı yazılmış ekip adları SQL'de bir kez çözülüyor. Böylece model bu hataları her soruda yeniden yapamıyor.

Salt okunurluğu prompt'a bırakmadım. Model ne yazarsa yazsın:
- sqlglot sorguyu ayrıştırıp yalnızca SELECT'e ve izinli view'lara izin veriyor;
- SQLite'ın authorizer'ı aynı kuralı motor seviyesinde tekrar uyguluyor, fonksiyonlarda da yalnızca bir izin listesine (count, sum, round, strftime…) izin veriyor;
- bağlantının kendisi salt okunur açılıyor ve başka veritabanı bağlayamıyor (`ATTACH` sınırı 0), yani üstteki iki katmandan bağımsız.

Yazmayı bu üçü engelliyor. Kaynak tüketimini ayrı sınırlar tutuyor: zaman aşımı, satır sınırı, tek değer için 10.000 karakter, sonuç başına 2 milyon karakter, 64 kolon; modele dönen sonuç en fazla 20.000 karakter. Agent tarafında bir adımda en fazla 3, bir soruda en fazla 12 sorgu, soru başına 200 bin token bütçesi ve 1.000 karakterlik soru sınırı var. Modelin cevabındaki Markdown görselleri ve bağlantıları arayüzde gösterilmeden önce temizleniyor; böylece bir teknisyen notuna gömülü talimat, cevaba dış adrese istek atan bir görsel ekletip veri sızdıramıyor.

Kendi incelememde bir açık buldum: alt sorguda gerçek bir tablonun adıyla tanımlanan bir CTE, dıştaki aynı adın izin listesinden kaçmasını sağlıyordu ve bu, iki katmanı birden aşıyordu. Kapattım: CTE adı veritabanındaki hiçbir nesneyle çakışamıyor, bir ad yalnızca kendi WITH'inin kapsamında CTE sayılıyor ve authorizer gerçek bir nesne adını CTE olarak tanımıyor. Saldırının varyantları testlerde.

Model cevabı verdiğinde, cevaptaki sayılar çalıştırılan sorguların sonuçlarında aranıyor. Bu kaba bir ağ: kaynağı hiçbir sorguda olmayan sayıyı (kafadan hesap, uydurma) yakalıyor, ama sayının doğru satırdan alındığını kanıtlamıyor; sonuç kümesi büyükse rastgele bir sayı da tesadüfen eşleşebiliyor. Bulunamayan sayı varsa cevap modele bir kez geri gönderiliyor; model düzeltmezse cevap "elle doğrulayın" uyarısıyla gösteriliyor. "Neden" sorularında model bulguyu sebep diye değil, doğrulanması gereken hipotez diye yazıyor ve sahada sorulacak soruyu ekliyor. Bilmediği ya da kapsam dışı sorularda model bunu açıkça söylüyor.

MTTR, duruş, "önümüzdeki çeyrek" gibi case'te bilerek tanımsız bırakılmış kavramları tek bir yerde tanımladım. Agent'ın prompt'u, eval'in altın cevapları ve dokümanlar aynı tanımı kullanıyor.

Prototip varsayılan olarak Gemini ile çalışıyor, OpenAI SDK'sı ve Gemini'nin OpenAI-uyumlu uç noktası üzerinden. Şirket içine geçişte kod değişmiyor; `LLM_URL` ve `LLM_MODEL` iç ağdaki vLLM sunucusunu gösteriyor ve aday model önce aynı eval'den geçiyor.

## Veride bulduğum sorunlar

| Sorun | Kayıt | Ne yaptım |
|---|---|---|
| Mükerrer iş emirleri (IE-004801 – IE-004815) | 15 | Analizden çıkardım; hiçbirine parça bağlı değil |
| Kapanış saati müdahaleden önce, fark hep tam 2 saat | 15 | Süre hesaplarından çıkardım, arıza sayımında tuttum |
| Duruş süresi iş emrinin açık kaldığı süreden uzun | 33 | İşaretleyip tuttum |
| Arıza kodu boş ama teknisyen notu var | 25 | Görev 2'de tahmin ettim, ayrı kolonda tutuyorum |
| Ekip adlarında büyük/küçük harf farkı | 30 | Normalize ettim |
| Açık iş emirlerinde kapanış ve işçilik boş | 47 | Süre hesaplarına girmiyor |
| Malzemelerde tarihsel fiyat yok | — | Güncel fiyatla hesaplıyorum; cevaplarda bu varsayım yazıyor |

Hepsi `v_veri_kalitesi` view'ında kayıt bazında duruyor; agent'a "veride hangi sorunlar var" diye de sorulabiliyor.

Asistan her ay yeni veriyle çalışacağı için bunları tek seferlik temizlik olarak bırakmadım. Her yeni veri yüklemesinde 29 kural koşuyor. Kural bir kaydı ya otomatik düzeltiyor, ya işaretliyor ya da karantinaya alıp veri sorumlusunun kararına bırakıyor. Ham veri hiç değişmiyor. Nasıl işleyeceği [VERI_KALITESI.md](docs/VERI_KALITESI.md)'de.

## Sınırlar

Duruş dakikasını üretim kaybı yerine kullanıyorum. Hat bazında ton/saat verisi gelirse önceliklendirme doğrudan kayıp üretime göre yapılmalı.

Odak sorularında asistan ağırlıklı bir skor kullanmıyor; ölçülen olguları gösterip seçim kuralını yazıyor. Bakım Müdürü başka bir öncelik kuralı isterse (ör. önce A kritikler ya da önce artan duruş) bunu soruda söylemesi yeterli. Stok yeterliliği son 6 ayın ortalama tüketimine dayanıyor; temin süresi ve minimum stok verisi olmadığı için kaba bir gösterge.

Arıza kodu doğruluğu bu veride yüksek, çünkü notlar sentetik ve kalıplı. Gerçek tesis verisinde daha düşük çıkacaktır; nasıl izleneceğini raporda yazdım.

Analiz soruları birkaç model çağrısı gerektirdiği için 20 ile 60 saniye arasında sürebiliyor.

## Demo hakkında

Demo Streamlit Community Cloud'da çalışıyor. Bağlantı herkese açık olduğu için `src/bakim/ui/demo_koruma.py` üç sınır koyuyor: giriş şifresi, tüm ziyaretçiler için günlük soru sınırı ve oturum başına soru sınırı. Şifre repoda açık yazdığı için erişim kontrolü değil, yalnızca bir kapı; tahmin denemelerini yine de sınırlıyor (oturumda 5 hatalı deneme, hatalı denemeler arasında artan bekleme, tüm ziyaretçiler için dakikada 20 hatalı denemede kilit). Günlük sayaç dosyaya atomik yazılıyor, dosya bozulursa o gün yeni soru kabul edilmiyor. Ayarlar `.streamlit/secrets.toml.example`'daki gibi. Değerler boş bırakılırsa uygulama yerelde olduğu gibi sınırsız çalışıyor. Analiz veritabanı repoda yok, uygulama ilk açılışta kendisi üretiyor. Günlük sayaç yeniden başlatmada sıfırlanabildiği için asıl güvence soru başına token bütçesi ve LLM sağlayıcısındaki aylık harcama sınırı. Değerlendirme bittikten sonra şifre değiştirilecek.

Projeyi iCloud ile senkronize edilen bir klasörde açarsanız `No module named 'bakim'` hatası alabilirsiniz. Sebebi iCloud'un `.venv` içindeki dosyaları gizli olarak işaretlemesi. Ortamı senkronize edilmeyen bir klasöre taşımak sorunu çözüyor:

```bash
mv .venv .venv.nosync && ln -s .venv.nosync .venv && chflags -R nohidden .venv.nosync
```
