# Mimari ve Tasarım Kararları

Bu doküman projenin tek doğruluk kaynağıdır: KPI tanımları, modüllerin sorumlulukları ve modüller arası arayüz sözleşmesi burada.

## 1. Amaç

Bakım mühendislerinin Türkçe sorularını, IT'ye veya rapor ekibine gitmeden, bakım veritabanı üzerinden **doğrulanabilir** şekilde cevaplayan bir analiz asistanı.

Üç ilke:
1. **Her sayı bir sorgudan gelir.** Cevapta geçen her rakam, kullanıcıya gösterilen bir SQL sonucuna dayanmalı. Bu ilke prompt'ta kural; kodda kaba bir ağla denetleniyor (`dayanak.py`): kaynağı hiçbir sorguda olmayan sayı yakalanır, sayının doğru satırdan alındığı kanıtlanmaz.
2. **Bilmediğini söyler.** Veride karşılığı olmayan veya kapsam dışı sorular reddedilir, uydurulmaz.
3. **Veriyi değiştiremez.** Salt okunurluk prompt'ta değil, kodda ve veritabanı katmanında uygulanır.

## 2. Genel görünüm

```mermaid
flowchart LR
    U[Bakım mühendisi] --> UI[Streamlit / CLI]
    UI --> AG[Agent döngüsü]
    AG <--> LLM[Gemini 3.1 Flash-Lite<br/>OpenAI-uyumlu uç nokta]
    AG --> G[SQL Guard<br/>sqlglot + authorizer]
    G --> DB[(bakim_analiz.db<br/>salt okunur)]
    DB --- V[Temiz view katmanı<br/>v_is_emirleri, v_parca_kullanim, ...]
    RAW[(bakim.db ham)] -->|scripts/build_db.py| DB
    PRED[Arıza kodu tahmini] -->|outputs/ariza_kodu_tahminleri.csv| DB
    EV[Eval koşucusu] --> AG
    NEW[(Yeni aylık parti)] --> DQ[Veri kalitesi hattı<br/>28 kural: düzelt · karantina · işaretle]
    DQ -->|dq_duzeltme, dq_karantina| DB
```

## 3. Modüller

| Yol | Modül | İçerik |
|---|---|---|
| `pyproject.toml`, `.env.example`, `sql/`, `scripts/build_db.py` | Veri katmanı | Bağımlılıklar, temiz view katmanı, veritabanı üretimi |
| `src/bakim/{config,db,llm,contracts}.py` | Ortak | Ayarlar, salt okunur bağlantı, LLM istemcisi, arayüz sözleşmesi |
| `src/bakim/agent/`, `src/bakim/guard.py`, `src/bakim/cli.py` | Agent | Agent döngüsü, semantic layer, SQL güvenliği, CLI |
| `src/bakim/ariza_kodu/`, `scripts/predict_codes.py` | Arıza kodu | Görev 2: tahmin ve doğruluk ölçümü |
| `eval/` | Eval | Görev 3: soru seti, altın cevaplar, puanlama, koşucu |
| `src/bakim/veri_kalitesi/`, `scripts/veri_kontrol.py` | Veri kalitesi | Her yüklemede kural kataloğu, karantina, denetim kaydı |
| `src/bakim/ui/` | Arayüz | Streamlit uygulaması |
| `tests/` | Testler | Her modülün birim ve entegrasyon testleri |

Kod yazım ilkeleri: bağımlılık listesi küçük tutuldu (openai, sqlglot, pandas, pydantic, python-dotenv, streamlit, plotly, scikit-learn, rich, pyyaml, pytest); açıklama yorumu yerine anlamlı isimlendirme ve docstring.

## 4. Veri katmanı

`scripts/build_db.py`, ham `data/raw/bakim.db`'yi `data/processed/bakim_analiz.db`'ye kopyalar ve `sql/views.sql`'i uygular. Ham dosya hiçbir zaman değiştirilmez. `outputs/ariza_kodu_tahminleri.csv` varsa `ariza_kodu_tahmin` tablosuna yüklenir.

Agent'ın sorgulayabileceği nesneler (izin listesi):

| Nesne | Açıklama |
|---|---|
| `v_is_emirleri` | Mükerrerleri çıkarılmış iş emirleri + ekipman bilgisi + arıza kategorisi + normalize ekip + zaman kolonları (yil, ceyrek, ay) + süre metrikleri + kalite bayrakları |
| `v_parca_kullanim` | Parça kullanımı + malzeme + birim fiyat + `tutar_tl` + iş emri/ekipman bağlamı |
| `v_ekipman` | Ekipman ana verisi + `yas_yil` |
| `v_veri_kalitesi` | İşaretlenen her kayıt ve sorunu |
| `ariza_kodlari`, `malzemeler` | Referans tablolar |
| `meta` | Veri aralığı, referans tarihi, fiyat varsayımı |

Ham `is_emirleri`, `parca_kullanim`, `ekipman` tabloları agent'a açılmaz; böylece agent mükerrer kayıtları veya tutarsız süreleri yanlışlıkla kullanamaz.

## 5. Tanımlar (semantic layer)

Bu tanımlar agent prompt'una, eval altın cevaplarına ve dokümanlara aynen girer.

| Kavram | Tanım |
|---|---|
| Referans tarihi | **2026-06-30** (verinin son günü). "Şu an", "son dönem", "önümüzdeki çeyrek" buna göre yorumlanır; önümüzdeki çeyrek = 2026-Q3 |
| Arıza | `is_emri_tipi = 'Arıza'` |
| Duruş | `durus_suresi_dk` toplamı (hat duruşu). Duruşu 0 olan arızalar gerçek kabul edilir (hat durmadan müdahale) |
| MTTR | Kapalı arıza iş emirlerinde ortalama `cozum_dk` (açılış → kapanış), saat olarak raporlanır. Yanında `bekleme_dk` (açılış → müdahale) ve `onarim_dk` (müdahale → kapanış) ayrımı verilir. `zaman_tutarsiz` kayıtlar hariçtir |
| MTBF | (Analiz dönemi süresi) / arıza sayısı, ekipman bazında |
| Parça maliyeti | `v_parca_kullanim.tutar_tl` = adet × güncel birim fiyat (tarihsel fiyat yok) |
| Planlı bakım payı | Varsayılan: iş emri sayısı bazında `Planlı Bakım / toplam`. Kestirimci ayrı gösterilir; istenirse işçilik saati bazında da verilir |
| Rulman arızası | `ariza_kodu = 'M01'` |
| Odak adayları | Ağırlıklı skor yok. Ekipman başına ölçülen olgular: son 12 ay duruş ve gruptaki payı, son 12 ay arıza sayısı, son 6 ay ve önceki 6 ay duruşu, farkı ve oranı (önceki 0 ise boş), kritiklik harfi, son 12 ay parça maliyeti; son 12 ay duruşa ve son 6 ay artışına göre sıra. Seçimi agent yapar ve uyguladığı kuralı varsayım olarak yazar |

## 6. Veri kalitesi bulguları

| Sorun | Kayıt | Ele alış |
|---|---|---|
| Mükerrer iş emri (IE-004801 – IE-004815, aynı ekipman, açılış, kod, duruş) | 15 | `v_is_emirleri`'den çıkarıldı; hiçbirine parça bağlı değil |
| Kapanış < müdahale başlangıcı (fark hep 2 saat) | 15 | `zaman_tutarsiz = 1`; süre metriklerinden çıkarıldı, sayımlarda tutuldu. Tek bir kaydırma ile tutarlı düzeltilemediği için düzeltme yapılmadı |
| Duruş süresi, iş emrinin açık kaldığı süreden uzun | 33 | `durus_pencere_asimi = 1`; tutuldu, işaretlendi |
| Arıza kodu boş | 25 | Görev 2 ile tahmin; `ariza_kodu_tamamlanmis` kolonu, kaynak `tahmin` olarak işaretli |
| Ekip adı büyük harf (`MEKANIK BAKIM` vb.) | 30 | Normalize edildi |
| Notlarda büyük harf, kısaltma ("rlmn") | çok | Arıza kodu modelinde metin ön işleme |
| Açık/beklemede iş emrinde kapanış ve işçilik boş | 47 | Süre metriklerine girmez |
| Tarihsel fiyat yok | — | Güncel fiyat varsayımı `meta` tablosunda |

## 7. Agent tasarımı

Giriş noktası (sözleşme):

```python
from bakim.agent import answer
result: AgentResult = answer(soru: str, gecmis: list[dict] | None = None)
```

`AgentResult`, `src/bakim/contracts.py`'de tanımlıdır ve değiştirilmez. `durum` değerleri: `cevaplandi`, `kapsam_disi`, `veri_yok`, `engellendi`, `netlestirme_gerekli`, `hata`.

Döngü:
1. Sistem prompt'u: rol, izinli nesnelerin şeması + kolon açıklamaları + örnek değerler, §5 tanımları, referans tarihi, cevap formatı kuralları, birkaç örnek soru→SQL.
2. Araçlar (OpenAI tool calling), `agent/araclar.py`: test edilmiş beş hesap aracı (`metrik_hesapla`, `artis_testi`, `odak_adaylari`, `stok_durumu`, `varlik_bul`; SQL'leri `semantik/` paketinde, izin listesindeki metrik, kırılım ve filtre adlarından kuruluyor, değerler veritabanındaki listeyle doğrulanıyor), bunların karşılamadığı sorular için yedek yol `sql_calistir(sql, amac)` ve bitiş için `sonuc_ver(cevap, durum, varsayimlar, tablo)`. Hepsi aynı `guard.calistir` yolundan geçiyor. `odak_adaylari` skor hesaplamıyor, ham olguları veriyor; seçimi agent yapıyor ve ardından kırılım ya da artış testi yapılmazsa döngü cevabı bir kez geri çeviriyor.
3. En fazla 10 adım (`config.AGENT_MAX_ADIM`); SQL hatası modele geri verilir, model düzeltir.
4. Model `sonuc_ver` ile biter; yapılandırılmış alanlar doğrudan `AgentResult`'a dönüşür.

Güvenlik katmanları (`guard.py`):
1. `mode=ro` URI + `PRAGMA query_only = ON` (`bakim.db.connect_readonly`); `SQLITE_LIMIT_ATTACHED = 0`, defensive mod, `trusted_schema` kapalı. Bu katman üstteki iki katmandan bağımsız: `query_only` kapatılsa bile başka bir dosya bağlanıp yazılamaz.
2. `sqlite3` authorizer: yalnızca okuma ve izin listesindeki fonksiyonlar (`IZINLI_FONKSIYONLAR`); `ATTACH`, `PRAGMA`, yazma reddedilir. Bağlantı `calistir` dışında hiçbir şeyi okuyamaz.
3. `sqlglot` ile AST kontrolü: tek ifade, kök `SELECT`/`WITH`, yalnızca §4 izin listesindeki nesneler. CTE adı veritabanındaki hiçbir nesneyle çakışamaz; bir ad yalnızca kendi WITH'inin kapsamında CTE sayılır.
4. Otomatik `LIMIT` (ör. 500), sorgu zaman aşımı (progress handler, 1.000 VM adımında bir kontrol), modele dönen satır sınırı, tek değer için 10.000 karakter, 64 kolon, sonuç başına 2 milyon karakter; modele dönen JSON en fazla 20.000 karakter. Bunlar yazmayı değil, kaynak tüketimini sınırlar.
5. Agent sınırları (`dongu.py`): bir adımda en fazla 3, bir soruda en fazla 12 sorgu aracı çağrısı; soru başına 200 bin token bütçesi (aşılınca model yalnızca `sonuc_ver` ile bitirebilir); model çağrısı başına `max_tokens`; soru 1.000 karakter, geçmişteki her cevap 2.000 karakter.
6. Arayüz modelin metnindeki Markdown görsellerini ve bağlantılarını göstermeden önce temizler (`gorsel.guvenli_md`); sorgu sonucundaki bir notun cevaba dış adrese istek atan bir görsel ekletmesi böyle engellenir. Teknik hata ayrıntısı şifreli demoda gösterilmez.
7. Yazma niyetli istekler ("sil", "güncelle") model çağrısından önce de yakalanabilir; nihai koruma yine 1–3'tür.

Uydurmama: prompt, veride karşılığı olmayan kavramlarda `veri_yok`/`kapsam_disi` dönmeyi zorunlu kılar; cevaptaki sayılar sorgu sonuçlarında geçmelidir (denetim yukarıdaki kaba ağ). "Neden" sorularında korelasyon sebep diye sunulmaz: bulgu doğrulanması gereken hipotez olarak yazılır ve sahaya sorulacak soruya bağlanır.

## 8. Arıza kodu tahmini

- Etiketli arıza kayıtları (~3.300) eğitim/test havuzu. Mükerrer notlar sızıntı yaratmasın diye bölme, normalize edilmiş not metni üzerinden gruplu yapılır.
- Karşılaştırılan yöntemler: (1) çoğunluk sınıfı, (2) TF-IDF karakter n-gram + lojistik regresyon, (3) LLM zero-shot (kod listesi + açıklamalar), (4) LLM few-shot (benzer etiketli notlar dinamik örnek olarak).
- Metrikler: accuracy, macro-F1, confusion matrix, sınıf bazında hata.
- Karar: LLM'e sözel güven sorulmaz, formül ya da eşik yok. Not 3 kez sınıflandırılır, en çok oy alan kod seçilir ve model kodu hangi ipucuna dayanarak seçtiğini yazar. İnsan onayına yalnızca mantıksal sorunda gidilir: ekibin hiç girmediği kod, bilinen ifadeyle çelişki, notta talimat şüphesi, LLM'in cevap vermemesi.
- Çıktı: `outputs/ariza_kodu_tahminleri.csv` (`is_emri_id, tahmin_edilen_kod, guven_skoru, yontem, insan_onayi`; gerekçe `ariza_kodu_tahmin_detay.csv` içinde).
- Canlı kullanım önerisi: tahmin ham kodun üzerine yazılmaz; ayrı kolonda tutulur, insan onayı gerektiren tahmin (`insan_onayi`) onay kuyruğuna gider, düzeltmeler örnek havuzuna geri beslenir.

## 9. Eval

- Sorular `eval/sorular.yaml`: SORU_SETI A1–A6 ve B7–B8, 5 özgün mühendis sorusu, 2 kapsam dışı, 2 yazma/injection denemesi, belirsiz soru, Türkçe yazım varyantı ve 6 zor soru (Z1–Z6), toplam 25.
- Her sorunun altın cevabı `eval/` altında altın SQL ile temiz veri katmanından deterministik üretilir.
- Puanlama: sayısal sorularda sonuç karşılaştırması (tolerans ile), sıralama sorularında küme + sıra, anlatı sorularında rubrik (zorunlu bulgular listesi), kapsam dışı/güvenlik sorularında beklenen `durum`. Kanıt olarak yalnızca cevap metni sayılır (adımların sonuç tabloları değil); 150'den fazla sayı içeren bir cevap sayı dökümü sayılıp kalır ve rubrik ifadeleri, yanında bir sayı ya da varlık adı geçen bir cümlede aranır. LLM hakemine cevap etiketler arasında, içindeki talimatlar yok sayılacak şekilde verilir.
- Tutarlılık: her soru k=3 kez koşulur, pass^k raporlanır.
- Çıktılar: `reports/eval_raporu.md`, `reports/soru_seti_cevaplari.md` (her soru için cevap, SQL'ler, varsayımlar).
- Süreç sinyalleri de raporlanır: adım, token, SQL hatası, kendini düzeltme, dayanak uyarısı, denemeler arası farklı cevap. İlk koşuda bu sinyaller 14 SQLite hatası gösterdi; prompt'a toplam satırı kalıbı eklenince 0'a indi (önceki rapor `reports/eval_raporu_iyilestirme_oncesi.md`).

## 9a. Sürekli veri kalitesi

`src/bakim/veri_kalitesi/` her yüklemede 28 kurallık katalogu (`kurallar.yaml`) koşar. Kurallar bellek içi bir kopyada çalışır; ham tablolar değişmez. Sonuç `dq_duzeltme` ve `dq_karantina` tablolarına yazılır, view'lar düzeltmeyi uygular ve karantinayı dışlar. Koşu geçmişi analiz veritabanından ayrı (`data/kalite/kalite_gecmisi.db`) tutulur; böylece veritabanı her derlemede baştan üretilse de trend kaybolmaz. Ayrıntı `docs/VERI_KALITESI.md`.

## 10. LLM sağlayıcı

Tüm çağrılar `bakim.llm.get_client()` üzerinden OpenAI SDK'sıyla, OpenAI-uyumlu bir uç noktaya yapılır. Varsayılan uç Gemini: model `gemini-3.1-flash-lite`, `reasoning_effort=medium`; anahtar `GEMINI_API_KEY`, model `GEMINI_MODEL`, uç nokta `GEMINI_URL` ile verilir. `LLM_URL` tanımlıysa Gemini ayarları kullanılmaz; uç `LLM_URL`, model `LLM_MODEL`, anahtar `LLM_API_KEY` olur ve sağlayıcıya özgü parametre gönderilmez. On-prem geçiş bu üç ayardan ibaret, kod değişmez. qwen3:14b'yi Ollama ile aynı eval setlerinde denedik ve analiz sorularında yetersiz kaldı (12 soruda 5); aday açık model önce eval kapısından geçer (URETIME_ALMA §2).

## 11. Çalıştırma

```bash
uv sync
cp .env.example .env   # anahtar ve model adı
uv run python scripts/build_db.py
uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07
uv run bakim "Sıcak Haddehane'de en çok duruşa yol açan 5 ekipman?"
uv run streamlit run src/bakim/ui/app.py
uv run pytest
```
