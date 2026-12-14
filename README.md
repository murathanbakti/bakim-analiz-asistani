# Bakım Analiz Asistanı

Çelik tesisindeki bakım mühendisleri için yazdığım bir analiz asistanı. Türkçe soru soruyorsunuz, asistan bakım veritabanını sorgulayıp cevap veriyor. Her cevabın altında çalıştırdığı SQL'ler, kullandığı tanımlar ve yaptığı varsayımlar da görünüyor; yani rakamın nereden geldiğini kontrol edebiliyorsunuz. Veritabanına yazamıyor.

Bakım Müdürü'nün talebi kısaca şuydu: duruşlar artmış gibi görünüyor, kaynak kısıtlı, mühendisler her soru için IT'ye rapor talebi açmasın. Repoda problem tanımı, çalışan prototip, eksik arıza kodlarının tahmini, eval ve şirket içinde canlıya alma planı var.

Canlı demo: https://kolac-analysis-test.streamlit.app/ (şifre `Admin123!`). Giriş yapıp kendi sorunuzu deneyebilirsiniz. Maliyet yüzünden günlük soru sınırı var.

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

Veriye ilk baktığımda beklediğimden farklı bir tablo çıktı. Toplam duruş artmıyor, en kötü çeyrek 2025'in ilk çeyreği. Artış tek bir yerde: Sıcak Haddehane'nin Finiş Hadde hattında rulman arızaları Ocak 2026'dan itibaren neredeyse iki katına çıkmış. Diğer arızalar azaldığı için toplamda görünmüyor. Ayrıntısı problem tanımında.

Agent'ı 25 soruluk bir setle ölçtüm: case'teki sorular, benim eklediğim mühendis soruları, kapsam dışı sorular, veriyi silmeye çalışan istekler ve belirsiz sorular. Her soru gerçek modelle (`gemini-3.8-flash`) üç kez soruldu ve 75 denemenin 74'ü geçti. Kalan bir deneme aslında doğru bir cevaptı ama anahtar kelimeli puanlayıcı yakalayamadı. Puanlayıcıyı sonradan değiştirmedim, raporda öyle duruyor.

İlk koşu da 75/75 geçmişti, ama loglarda 14 SQL hatası vardı. Model, sonuca "Toplam" satırı eklemek için SQLite'ın desteklemediği kalıplar deniyor, hata alınca da düzeltip yeniden deniyordu. Prompt'a doğru kalıbı ekledim, sayı kontrolünün yılları rakam sanmasını da düzelttim. Yeniden koşunca SQL hatası sıfıra indi ve ortalama süre 35 saniyeden 22'ye düştü. İki rapor da repoda: [önce](reports/eval_raporu_iyilestirme_oncesi.md), [sonra](reports/eval_raporu.md).

Canlı demoyu denerken basit bir "ilk 5 ekipman" sorusunun 4 sorgu ve 32 saniye sürdüğünü gördüm. Cevap ilk sorguda hazırdı. Model aynı sorguyu pay eklemek için yeniden yazıyor, dokümanda zaten yazan bir bilgiyi de sorgulayarak kontrol ediyordu. Prompt'a liste ve sıralama sorularında tek sorgunun yettiğini yazdım. Maliyet yüzünden bu sefer tam eval yerine 8 soruyu birer kez koştum: 7 basit soruda ortalama adım 3,2'den 1,7'ye, süre 21 saniyeden 14'e, token 32 binden 19,5 bine indi. Analiz sorusu B7 yine 4 sorgu attı ve geçti, yani derin analiz kısalmadı. Rapor: [reports/eval_raporu_tek_sorgu_kurali.md](reports/eval_raporu_tek_sorgu_kurali.md).

Arıza kodu tahmininde, rastgele bölünmüş testte basit bir TF-IDF modeli bile %100 çıkıyordu. Sebebi notların az sayıda kalıp cümleden üretilmiş olması: model ezberliyordu. Aynı cümlenin hem eğitimde hem testte olmaması için gruplu doğrulama yaptım. Bu şekilde ölçünce macro-F1 TF-IDF'te 0,80, benzer geçmiş notları örnek veren LLM'de 1,00 çıktı. 25 eksik kodun hepsi güven eşiğinin üstünde kaldı; eşiğin altında kalanlar insana gidecek şekilde tasarlandı.

`uv run pytest` 301 test koşuyor, LLM gerektirmiyor ve 13 saniye kadar sürüyor. Bunların 115'i SQL güvenliği için.

## Kurulum

Python 3.12 ve [uv](https://docs.astral.sh/uv/) gerekiyor.

```bash
uv sync
cp .env.example .env
uv run python scripts/build_db.py
```

`.env` dosyasına bir LLM anahtarı ve model adı girin. OpenAI-uyumlu her uç nokta çalışıyor (OpenAI, Gemini, Ollama, vLLM). `build_db.py` ham `data/raw/bakim.db`'den analiz veritabanını üretir; ham dosyaya dokunmaz.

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

Agent, LangChain gibi bir çerçeve kullanmadan yazılmış 250 satırlık bir döngü. Modelin üç aracı var: SQL çalıştırmak, bir kolondaki örnek değerlere bakmak ve cevabı vermek. En fazla 8 adımda cevaba ulaşması gerekiyor. Ayrıntılar [ARCHITECTURE.md](docs/ARCHITECTURE.md)'de; en çok üzerinde durduğum birkaç karar:

Model ham tablolara değil, temiz bir view katmanına bakıyor. Mükerrer kayıtlar, tutarsız saatler ve farklı yazılmış ekip adları SQL'de bir kez çözülüyor. Böylece model bu hataları her soruda yeniden yapamıyor.

Salt okunurluğu prompt'a bırakmadım. Model ne yazarsa yazsın, yazma işlemini dört ayrı katman durduruyor:
- sqlglot sorguyu ayrıştırıp yalnızca SELECT'e ve izinli view'lara izin veriyor;
- SQLite'ın authorizer'ı aynı kuralı motor seviyesinde tekrar uyguluyor;
- sorguya zaman aşımı ve satır sınırı konuyor;
- bağlantının kendisi salt okunur açılıyor.

Model cevabı verdiğinde, cevaptaki her sayı çalıştırılan sorguların sonuçlarında aranıyor. Bulunamayan sayı varsa cevap modele geri gönderiliyor. Bilmediği ya da kapsam dışı sorularda model bunu açıkça söylüyor.

MTTR, duruş, "önümüzdeki çeyrek" gibi case'te bilerek tanımsız bırakılmış kavramları tek bir yerde tanımladım. Agent'ın prompt'u, eval'in altın cevapları ve dokümanlar aynı tanımı kullanıyor.

Prototip Gemini ile çalışıyor. Şirket içine geçerken kod değişmiyor, yalnızca `LLM_BASE_URL` iç ağdaki vLLM sunucusuna çevriliyor.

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

Odak skorunun ağırlıkları benim önerim, Bakım Müdürü'yle birlikte ayarlanması gerekiyor. Asistan skorun bileşenlerini ayrı ayrı da verdiği için ağırlıkları değiştirmek kod değişikliği gerektirmiyor.

Arıza kodu doğruluğu bu veride yüksek, çünkü notlar sentetik ve kalıplı. Gerçek tesis verisinde daha düşük çıkacaktır; nasıl izleneceğini raporda yazdım.

Analiz soruları birkaç model çağrısı gerektirdiği için 20 ile 60 saniye arasında sürebiliyor.

## Demo hakkında

Demo Streamlit Community Cloud'da çalışıyor. Bağlantı herkese açık olduğu için `src/bakim/ui/demo_koruma.py` üç sınır koyuyor: giriş şifresi, tüm ziyaretçiler için günlük soru sınırı ve oturum başına soru sınırı. Ayarlar `.streamlit/secrets.toml.example`'daki gibi. Değerler boş bırakılırsa uygulama yerelde olduğu gibi sınırsız çalışıyor. Analiz veritabanı repoda yok, uygulama ilk açılışta kendisi üretiyor. Günlük sayaç yeniden başlatmada sıfırlandığı için asıl güvence LLM sağlayıcısındaki aylık harcama sınırı.

Projeyi iCloud ile senkronize edilen bir klasörde açarsanız `No module named 'bakim'` hatası alabilirsiniz. Sebebi iCloud'un `.venv` içindeki dosyaları gizli olarak işaretlemesi. Ortamı senkronize edilmeyen bir klasöre taşımak sorunu çözüyor:

```bash
mv .venv .venv.nosync && ln -s .venv.nosync .venv && chflags -R nohidden .venv.nosync
```
