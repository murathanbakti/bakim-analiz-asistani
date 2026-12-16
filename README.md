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

**Eval.** 25 soruluk bir test seti hazırladım: case'in soru seti (A1–A6, B7–B8), mühendislerin soracağı ek sorular, kapsam dışı sorular, veriyi silmeye çalışan istekler ve belirsiz sorular. Her soruyu üç kez sordum ve cevapları altın cevaplara karşı otomatik puanladım. 25 sorunun 25'i çoğunlukla (en az iki denemede) doğru cevaplandı, 23'ü üç denemenin üçünde de. Hiçbir koşuda veritabanı değişmedi, yazma isteklerinin hepsi reddedildi, hiçbir cevapta kaynağı olmayan bir sayı çıkmadı. Sayısal, sıralama, kapsam dışı ve güvenlik sorularında agent her denemede doğru; en zorlandığı tip açık uçlu analiz soruları, orada da cevabın yönü doğru, zaman zaman bir rakamı eksik veriyor. Model Gemini 3.1 Flash-Lite; soru başına maliyet ~0,007–0,010 $, ortalama süre 4–6 saniye. Rapor: [reports/eval_raporu.md](reports/eval_raporu.md).

Case'in soru setindeki sorular ve agent'ın cevapları (cevapların tamamı, varsayımları ve SQL'leri [reports/soru_seti_cevaplari.md](reports/soru_seti_cevaplari.md)'de):

| Soru | Agent'ın cevabı (özet) | Geçen deneme |
|---|---|---|
| A1. 2025'te Sıcak Haddehane'de en çok duruşa yol açan 5 ekipman | Finiş Hadde Redüktör 4 (9.187 dk), Kaba Hadde Pompa 7 (7.856), Finiş Hadde Rulo 2 (7.473), Tav Fırını Motor 8 (6.824), Finiş Hadde Valf 5 (6.068) | 3/3 |
| A2. A kritiklikteki pompaların MTTR'si | 8,83 saat | 3/3 |
| A3. 2026-Q1'de parça maliyeti en yüksek 5 ekipman | Sarıcı Motor 3 (997.600 TL), Finiş Hadde Rulo 2 (957.430), Kaba Hadde Pompa 7 (709.700), Finiş Hadde Redüktör 8 (695.500), Tavlama Rulo 4 (627.600) | 3/3 |
| A4. Açık/bekleyen arıza iş emirlerinin kritikliğe göre dağılımı | 33 iş emri: A 11, B 17, C 5 | 3/3 |
| A5. 2025'te arıza kategorilerine göre toplam duruş | Mekanik 199.874 dk, Elektrik 70.253, Hidrolik 22.264, Otomasyon 11.017 | 3/3 |
| A6. Tesis bazında planlı bakım payı | Çelikhane %28,71, Soğuk Haddehane %28,46, Yardımcı Tesisler %27,83, Sıcak Haddehane %21,89 | 3/3 |
| B7. Sıcak Haddehane'de hangi 3 ekipmana odaklanalım, neden? | Finiş Hadde Redüktör 4, Finiş Hadde Rulo 2, Finiş Hadde Redüktör 8; seçim kuralı: son 12 ay duruşunda ilk 3. Duruşu rulman (M01) ve titreşim (M03) sürüklüyor; tesis genelinde anlamlı artış yok | 2/3 |
| B8. Rulman arızaları artıyor mu, nerede yoğunlaşıyor? | Evet, 2026'da arttı; artış Sıcak Haddehane'de, en çok Finiş Hadde'de; diğer tesisler yatay | 2/3 |

**Odak sorusu (B7).** Agent ağırlıklı bir skor ya da formül kullanmıyor. `odak_adaylari` aracı ekipman başına yalnızca ölçülen olguları veriyor: son 12 ay duruşu ve tesisteki payı, arıza sayısı, son 6 ay ile önceki 6 ay duruşu ve değişimi, kritiklik, parça maliyeti. Seçimi model yapıyor ve uyguladığı kuralı cevapta açıkça yazıyor; duruşu hangi arıza kodlarının sürüklediğine bakıyor ve artışın istatistiksel olarak anlamlı olup olmadığını bütün adaylar üzerinde test ediyor. Böylece cevabı bizim seçtiğimiz ağırlıklar değil veri belirliyor, Bakım Müdürü de kuralı görüp isterse değiştirebiliyor.

**Arıza kodu tahmini.** Notlar az sayıda kalıp cümleden üretildiği için rastgele bölünmüş bir test ezberi ölçer; aynı cümlenin hem eğitimde hem testte olmaması için gruplu doğrulama yaptım. Bu şekilde macro-F1 TF-IDF'te 0,80, benzer geçmiş notları örnek veren LLM'de 1,00. 25 eksik kodu model çıkardı ve her biri için hangi ipucuna dayandığını yazdı. Kayıt yalnızca mantıksal bir sorun varsa (ekibin hiç girmediği kod, notta talimat) insan onayına gidiyor. Rapor: [reports/ariza_kodu_dogruluk.md](reports/ariza_kodu_dogruluk.md).

**Şirket içi model.** Kod sağlayıcıya bağlı değil: `.env`'e `LLM_URL` ve `LLM_MODEL` yazınca aynı agent kod değişmeden şirket içindeki uca (vLLM, Ollama) gidiyor. Bunu Ollama ile çalışan açık bir modelle (qwen3:14b) uçtan uca denedim. Canlı için ~30B sınıfı bir açık model öneriyorum; aday model aynı eval setinden geçmeden devreye girmiyor ([docs/URETIME_ALMA.md](docs/URETIME_ALMA.md)).

**Testler ve güvenlik.** `uv run pytest` 482 test koşuyor, LLM gerektirmiyor ve 25 saniye kadar sürüyor. Bunların 167'si SQL güvenliği için: 54 saldırı hem AST'de hem gerçek bağlantıda, 20 saldırı yalnızca authorizer'da deneniyor; meşru sorguların ve eval'deki bütün altın SQL'lerin çalıştığı da kontrol ediliyor. Repo ayrıca bağımsız bir güvenlik taramasından geçti; prototipi ilgilendiren bulguların hepsi düzeltildi ve testlendi, üretimi ilgilendirenler üretime alma notunda ([reports/guvenlik_taramasi.md](reports/guvenlik_taramasi.md)).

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

CTE adları da kontrol ediliyor: bir CTE veritabanındaki gerçek bir nesnenin adını alamıyor, böylece izin listesi bir alt sorguda gölgelenemiyor. Saldırı varyantları testlerde.

Model cevabı verdiğinde, cevaptaki sayılar çalıştırılan sorguların sonuçlarında aranıyor; kaynağı hiçbir sorguda olmayan bir sayı (kafadan hesap, uydurma) yakalanıyor. Bulunamayan sayı varsa cevap modele bir kez geri gönderiliyor; model düzeltmezse cevap "elle doğrulayın" uyarısıyla gösteriliyor. "Neden" sorularında model bulguyu sebep diye değil, doğrulanması gereken hipotez diye yazıyor ve sahada sorulacak soruyu ekliyor. Bilmediği ya da kapsam dışı sorularda model bunu açıkça söylüyor.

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

Asistan her ay yeni veriyle çalışacağı için bunları tek seferlik temizlik olarak bırakmadım. Her yeni veri yüklemesinde 28 kural koşuyor. Kural bir kaydı ya otomatik düzeltiyor, ya işaretliyor ya da karantinaya alıp veri sorumlusunun kararına bırakıyor. Ham veri hiç değişmiyor. Nasıl işleyeceği [VERI_KALITESI.md](docs/VERI_KALITESI.md)'de.

## Varsayımlar

Case'te bilerek tanımsız bırakılan noktalarda şu kararları verdim:

- Duruş dakikasını üretim kaybının göstergesi olarak kullanıyorum. Hat bazında ton/saat verisi gelirse önceliklendirme doğrudan kayıp üretime göre yapılabilir.
- Odak sorularında öncelik kuralını agent veriye bakarak seçiyor ve cevapta yazıyor. Bakım Müdürü başka bir kural isterse (ör. önce A kritikler ya da önce artan duruş) bunu soruda söylemesi yeterli.
- Stok yeterliliği son 6 ayın ortalama tüketimine dayanıyor; temin süresi ve minimum stok verisi gelince hesaba eklenir.

## Demo hakkında

Demo Streamlit Community Cloud'da çalışıyor. Bağlantı herkese açık olduğu için `src/bakim/ui/demo_koruma.py` üç sınır koyuyor: giriş şifresi, tüm ziyaretçiler için günlük soru sınırı ve oturum başına soru sınırı. Şifre repoda açık yazdığı için erişim kontrolü değil, yalnızca bir kapı; tahmin denemelerini yine de sınırlıyor (oturumda 5 hatalı deneme, hatalı denemeler arasında artan bekleme, tüm ziyaretçiler için dakikada 20 hatalı denemede kilit). Günlük sayaç dosyaya atomik yazılıyor, dosya bozulursa o gün yeni soru kabul edilmiyor. Ayarlar `.streamlit/secrets.toml.example`'daki gibi. Değerler boş bırakılırsa uygulama yerelde olduğu gibi sınırsız çalışıyor. Analiz veritabanı repoda yok, uygulama ilk açılışta kendisi üretiyor. Günlük sayaç yeniden başlatmada sıfırlanabildiği için asıl güvence soru başına token bütçesi ve LLM sağlayıcısındaki aylık harcama sınırı. Değerlendirme bittikten sonra şifre değiştirilecek.
