# Bakım Analiz Asistanı

Çelik tesisi bakım ekibi için, Türkçe soruları bakım veritabanı üzerinden cevaplayan salt okunur bir analiz asistanı. Mühendis soruyu yazıyor; asistan veriyi birkaç adımda sorguluyor, cevabı veriyor ve cevabın dayandığı her SQL'i, kullandığı tanım ve varsayımları yanında gösteriyor.

Bakım Müdürü'nün talebi şuydu: duruşlar artmış gibi görünüyor, kaynak kısıtlı, mühendisler her soru için IT'ye gitmeden veriden cevap alabilmeli. Bu repo o talebe verdiğim cevap: problem tanımı, çalışan prototip, eksik arıza kodlarının tahmini, ölçme ve şirket içinde canlıya alma planı.

**Canlı demo:** [kolac-analysis-test.streamlit.app](https://kolac-analysis-test.streamlit.app/) · şifre `Admin123!`. Giriş yapıp kendi sorunuzu sorabilirsiniz; demo günlük soru sınırıyla çalışıyor.

## Teslimler nerede

| Case'in istediği | Dosya |
|---|---|
| Problem tanımı | [docs/PROBLEM_TANIMI.md](docs/PROBLEM_TANIMI.md) |
| Mimari ve tasarım kararları | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Bakım analiz agent'ı (Görev 1) | [src/bakim/agent/](src/bakim/agent/), [src/bakim/guard.py](src/bakim/guard.py) |
| Soru setinin cevapları, SQL'ler ve varsayımlar | [reports/soru_seti_cevaplari.md](reports/soru_seti_cevaplari.md) |
| Eksik arıza kodu tahmini ve doğruluk raporu (Görev 2) | [outputs/ariza_kodu_tahminleri.csv](outputs/ariza_kodu_tahminleri.csv), [reports/ariza_kodu_dogruluk.md](reports/ariza_kodu_dogruluk.md) |
| Eval seti ve sonuçları (Görev 3) | [eval/sorular.yaml](eval/sorular.yaml), [reports/eval_raporu.md](reports/eval_raporu.md) |
| Üretime alma notu (on-prem, açık kaynak model) | [docs/URETIME_ALMA.md](docs/URETIME_ALMA.md) |
| Sürekli veri kalitesi hattı | [docs/VERI_KALITESI.md](docs/VERI_KALITESI.md), [reports/veri_kalitesi_raporu.md](reports/veri_kalitesi_raporu.md) |
| Kodun dosya dosya anlatımı | [docs/KOD_REHBERI.md](docs/KOD_REHBERI.md) |
| Kararlar, alternatifler ve "neden X değil" (animasyonlu, tarayıcıda açılır) | [docs/karar_dosyasi.html](docs/karar_dosyasi.html) |

## Kısaca sonuçlar

- **Agent:** Eval setinde 25 soru var: soru setinin tamamı, kendi eklediğim mühendis soruları, kapsam dışı, yazma/prompt injection, belirsiz ve 6 zor soru. Her soru gerçek modelle (`gemini-3.8-flash`) 3 kez koşuldu: 75 denemenin 74'ü geçti, veritabanının parmak izi hiç değişmedi. Kaybedilen tek B8 denemesi aslında doğru bir cevap; anahtar kelimeli rubrik "artışın tamamı Sıcak Haddehane kaynaklı" ifadesini yakalamadı. Rubriği sonradan değiştirmedim, raporda puanlayıcının sınırı olarak duruyor.
- **Eval'in yönlendirdiği iyileştirme:** İlk k=3 koşusu 75/75 geçmişti ama 14 SQLite hatası gösteriyordu; 13'ü "Toplam" satırı eklemek için SQLite'ın desteklemediği kalıplardan. Prompt'a doğru kalıbı ekledim ve dayanak kontrolünün yılları sayı saymasını düzelttim. Yeniden koşuda SQL hatası 14 → 0, ortalama süre 35 → 22 sn, medyan token 38 bin → 32 bin, yanlış dayanak uyarısı 3 → 0. Önceki rapor [reports/eval_raporu_iyilestirme_oncesi.md](reports/eval_raporu_iyilestirme_oncesi.md), güncel rapor [reports/eval_raporu.md](reports/eval_raporu.md).
- **Testler:** `uv run pytest` ile 301 otomatik test, LLM'siz, yaklaşık 13 saniye. Bunların 115'i SQL güvenliği: 42 saldırı hem AST'de hem çalıştırmada reddediliyor, 13 saldırı AST atlanınca authorizer'da duruyor.
- **Arıza kodu tahmini:** Benzer geçmiş notları örnek olarak veren LLM (few-shot), gruplu çapraz doğrulamada en iyi yöntem çıktı; TF-IDF taban çizgisi ve zero-shot LLM ile karşılaştırması, güven skoru ve insan onayı eşiği [raporda](reports/ariza_kodu_dogruluk.md). 25 kaydın hepsi eşiğin üstünde.
- **Veri ne diyor:** Toplam duruş aslında artmıyor; en yüksek çeyrek 2025-Q1. Gerçek artış Sıcak Haddehane'de, özellikle Finiş Hadde'de rulman arızalarında. Kritik parçalarda stok da ayrı bir risk. Ayrıntı [problem tanımında](docs/PROBLEM_TANIMI.md).

## Kurulum ve çalıştırma

Gerekenler: Python 3.12 ve [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env
```

`.env` içinde bir sağlayıcı bloğunu açıp anahtar ve model adını girin. Kod OpenAI-uyumlu her uç noktayla çalışır: OpenAI, Gemini, Ollama, vLLM.

```bash
uv run python scripts/build_db.py
```

Ham `data/raw/bakim.db`'den temiz view katmanlı analiz veritabanını üretir; ham dosyaya dokunmaz. Arıza kodu tahminleri varsa onları da yükler.

```bash
uv run bakim "Sıcak Haddehane'de 2025'te en çok duruşa yol açan 5 ekipman hangisi?"
```

Komut satırı. Argümansız çalıştırılırsa etkileşimli moda geçer.

```bash
uv run streamlit run src/bakim/ui/app.py
```

Web arayüzü. Anahtar yoksa ya da `BAKIM_UI_MOCK=1` verilirse gerçek veriyle çalışan demo moduna geçer.

```bash
uv run python scripts/predict_codes.py
```

Arıza kodu tahmini ve doğruluk değerlendirmesi. LLM cevapları önbellekte tutulduğu için tekrar koşmak ücretsiz; `--llm-yok` ile anahtarsız çalışır.

```bash
uv run python -m eval.run --k 3
```

Eval. Her soruyu k kez sorar, raporları `reports/` altında yeniden üretir.

```bash
uv run pytest
```

## Canlı demo

Uygulama şifreli bir demo olarak Streamlit Community Cloud'da çalışıyor: [kolac-analysis-test.streamlit.app](https://kolac-analysis-test.streamlit.app/), şifre `Admin123!`. Herkese açık bir bağlantıda maliyeti ve kötüye kullanımı sınırlamak için `src/bakim/ui/demo_koruma.py` üç koruma ekliyor: giriş şifresi, bütün ziyaretçiler için günlük soru sınırı ve oturum başına soru sınırı. Ayarlar boşsa uygulama yerelde olduğu gibi korumasız çalışır.

Kurulum:

1. [share.streamlit.io](https://share.streamlit.io) → Create app → bu repo, dal `master`, ana dosya `src/bakim/ui/app.py`.
2. Advanced settings → Python 3.12.
3. Secrets alanına `.streamlit/secrets.toml.example` içeriğini kendi değerlerinizle yapıştırın (API anahtarı, demo şifresi, sınırlar).
4. LLM sağlayıcısında projeye düşük bir aylık harcama sınırı koyun; asıl maliyet güvencesi budur.

Karar dosyası (`docs/karar_dosyasi.html`) da kenar çubuğundaki "Karar dosyası" düğmesiyle aynı uygulamanın içinde, aynı şifrenin arkasında açılıyor; ayrı bir yayın gerekmiyor.

Analiz veritabanı repoda yok; uygulama ilk açılışta `scripts/build_db.py`'yi çalıştırıp birkaç saniyede üretir. Günlük sayaç konteynerin geçici diskinde tutulduğu için uygulama yeniden başlarsa sıfırlanır; bu yüzden sağlayıcıdaki harcama sınırı ayrıca gerekli.

## Mimari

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

Ayrıntılı tasarım [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) içinde. Öne çıkan kararlar:

- **Agent ham tablolara değil temiz bir view katmanına bakıyor.** Mükerrer kayıtlar, tutarsız zaman damgaları ve ekip adı yazımları SQL'de bir kez çözülüyor. Model bu hataları her soruda yeniden yapamıyor.
- **Tanımlar tek yerde.** MTTR, duruş, odak skoru, referans tarihi gibi bilerek tanımsız bırakılmış kavramların tanımı mimari dokümanda; aynı metin agent prompt'una, eval altın cevaplarına ve dokümanlara giriyor.
- **Salt okunurluk prompt'a bırakılmadı.** Dört katman var: veritabanı `mode=ro` + `query_only` ile açılıyor; sqlglot sorgunun AST'sini denetliyor (tek ifade, yalnızca SELECT/WITH, yalnızca izinli nesneler); SQLite authorizer motor seviyesinde yazmayı, ATTACH'ı, PRAGMA'yı ve ham tablolara erişimi reddediyor. Zaman aşımı ve satır sınırı da var.
- **Uydurmaya karşı kod tarafında kontrol.** Agent cevabı bitirirken cevaptaki her sayı çalıştırılan sorguların sonuçlarında aranıyor; bulunamazsa cevap modele geri dönüyor. Modelin cevabı bir `durum` alanıyla bitiyor: cevaplandı, veri yok, kapsam dışı, engellendi, netleştirme gerekli.
- **Sağlayıcıdan bağımsız LLM katmanı.** Prototip Gemini ile çalışıyor; şirket içine geçişte yalnızca `LLM_BASE_URL` iç ağdaki vLLM sunucusuna çevriliyor.

## Veride fark ettiğim sorunlar

| Sorun | Kayıt | Ne yaptım |
|---|---|---|
| Mükerrer iş emirleri (IE-004801 – IE-004815; aynı ekipman, açılış zamanı, kod ve duruş) | 15 | Analizlerden çıkardım. Hiçbirine parça bağlı değil. |
| Kapanış, müdahale başlangıcından önce; fark her seferinde tam 2 saat | 15 | Süre metriklerinden çıkardım, sayımlarda tuttum. Tek bir kaydırma bütün kayıtları tutarlı hale getirmediği için düzeltmeye çalışmadım. |
| Duruş süresi, iş emrinin açık kaldığı süreden uzun | 33 | İşaretledim, tuttum. |
| Arıza kodu boş, teknisyen notu var | 25 | Görev 2 ile tahmin ettim; tahmin ayrı kolonda ve kaynağı `tahmin` olarak işaretli, orijinal kodun üzerine yazılmıyor. |
| Ekip adında büyük harf varyantları (`MEKANIK BAKIM` vb.) | 30 | Normalize ettim. |
| Notlarda büyük harf, kısaltma ("rlmn"), kalıp ön ve son ekler | çok | Arıza kodu tahmininde normalizasyonla ele aldım. |
| Açık ve bekleyen iş emirlerinde kapanış ve işçilik boş | 47 | Süre metriklerine girmiyor. |
| Malzemelerde tarihsel fiyat yok | — | Maliyetleri güncel birim fiyatla hesaplıyorum; bu varsayım veritabanındaki `meta` tablosunda ve agent'ın cevaplarında yazıyor. |

Bunların hepsi `v_veri_kalitesi` view'ında kayıt bazında duruyor; agent'a "veride hangi kalite sorunları var" diye sorulabiliyor.

Ürün her ay yeni veriyle çalışacağı için bu kararlar tek seferlik temizlik olarak kalmıyor: `src/bakim/veri_kalitesi/` altındaki 29 kurallık katalog her yüklemede koşuyor. Kurallar kaydı otomatik düzeltiyor, işaretliyor ya da karantinaya alıyor. Ham veri hiç değişmiyor; düzeltmeler denetim kaydıyla ayrı tabloda tutuluyor. Örnek bir Temmuz 2026 partisiyle demo:

```bash
uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07
```

İşletme modeli, roller ve neden hazır bir araç kullanmadığım [docs/VERI_KALITESI.md](docs/VERI_KALITESI.md) içinde.

## Repo yapısı

```
data/raw/            case ile gelen veri (değiştirilmez)
sql/views.sql        temiz view katmanı, meta tablosu
data/incoming/       örnek yeni parti (Temmuz 2026, bilinçli hatalarla)
data/kalite/         kalite koşu geçmişi ve karantina kararları
scripts/             build_db.py, predict_codes.py, veri_kontrol.py, ornek_yeni_parti.py
src/bakim/
  agent/             döngü, araçlar, semantic layer, sayı-dayanak kontrolü
  guard.py           SQL güvenlik katmanı
  ariza_kodu/        arıza kodu tahmini
  ui/                Streamlit arayüzü ve demo koruması
  veri_kalitesi/     kural kataloğu (kurallar.yaml) ve kontrol motoru
  cli.py             komut satırı
  config.py, db.py, llm.py, contracts.py
eval/                soru seti, altın cevaplar, puanlama, koşucu
reports/             eval raporu, soru seti cevapları, arıza kodu doğruluk ve veri kalitesi raporları
outputs/             tahmin CSV'leri, ara sonuçlar, geri bildirim kaydı
docs/                problem tanımı, mimari, üretime alma, veri kalitesi, kod rehberi, karar dosyası
tests/               birim ve entegrasyon testleri
```

## Bilinen sınırlar

- Önceliklendirmede duruş dakikası üretim kaybının vekili olarak kullanılıyor; hat bazında ton/saat verisi gelirse odak skoru doğrudan kayıp üretimle ağırlıklandırılmalı.
- Odak skoru ağırlıkları benim önerim. Asistan ham bileşenleri de verdiği için ağırlık değiştirmek kod değişikliği gerektirmiyor.
- Arıza kodu tahminindeki yüksek doğruluk, bu verideki notların az sayıda kalıp ifadeden üretilmiş olmasından kaynaklanıyor. Gerçek tesis verisinde daha düşük doğruluk beklenmeli; raporda bunu ve nasıl izleneceğini yazdım.
- Agent her soruda birkaç model çağrısı yapıyor; analiz soruları 30–60 saniye sürebiliyor.

## Sorun giderme

Proje iCloud ile senkronize edilen bir klasördeyse (ör. macOS'ta Belgeler), iCloud `.venv` içindeki dosyaları birkaç saniye içinde gizli (`hidden`) olarak işaretliyor. Python 3.12 gizli `.pth` dosyalarını atladığı için `ModuleNotFoundError: No module named 'bakim'` hatası çıkıyor. Kalıcı çözüm, sanal ortamı iCloud'un senkronize etmediği `.nosync` uzantılı bir klasöre taşıyıp yerine bağlantı koymak:

```bash
mv .venv .venv.nosync && ln -s .venv.nosync .venv && chflags -R nohidden .venv.nosync
```
