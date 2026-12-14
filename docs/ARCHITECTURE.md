# Mimari ve Tasarım Kararları

Bu doküman projenin tek doğruluk kaynağıdır. Paralel çalışan geliştirme oturumları buradaki tanımlara, dosya sahipliğine ve arayüz sözleşmesine uyar.

## 1. Amaç

Bakım mühendislerinin Türkçe sorularını, IT'ye veya rapor ekibine gitmeden, bakım veritabanı üzerinden **doğrulanabilir** şekilde cevaplayan bir analiz asistanı.

Üç ilke:
1. **Her sayı bir sorgudan gelir.** Cevapta geçen her rakam, kullanıcıya gösterilen bir SQL sonucuna dayanır.
2. **Bilmediğini söyler.** Veride karşılığı olmayan veya kapsam dışı sorular reddedilir, uydurulmaz.
3. **Veriyi değiştiremez.** Salt okunurluk prompt'ta değil, kodda ve veritabanı katmanında uygulanır.

## 2. Genel görünüm

```mermaid
flowchart LR
    U[Bakım mühendisi] --> UI[Streamlit / CLI]
    UI --> AG[Agent döngüsü]
    AG <--> LLM[LLM<br/>OpenAI-uyumlu API<br/>OpenAI · Gemini · Ollama · vLLM]
    AG --> G[SQL Guard<br/>sqlglot + authorizer]
    G --> DB[(bakim_analiz.db<br/>salt okunur)]
    DB --- V[Temiz view katmanı<br/>v_is_emirleri, v_parca_kullanim, ...]
    RAW[(bakim.db ham)] -->|scripts/build_db.py| DB
    PRED[Arıza kodu tahmini] -->|outputs/ariza_kodu_tahminleri.csv| DB
    EV[Eval koşucusu] --> AG
```

## 3. Dizin yapısı ve sahiplik

| Yol | Sahip (iş paketi) | İçerik |
|---|---|---|
| `pyproject.toml`, `.env.example`, `sql/`, `scripts/build_db.py` | Temel | Bağımlılıklar, temiz veri katmanı |
| `src/bakim/{config,db,llm,contracts}.py` | Temel | Ortak modüller ve arayüz sözleşmesi |
| `docs/ARCHITECTURE.md`, `docs/ARASTIRMA_NOTLARI.md` | Temel | Bu doküman, araştırma özeti |
| `src/bakim/agent/`, `src/bakim/guard.py`, `src/bakim/cli.py`, `tests/test_guard.py`, `tests/test_agent*.py` | **İP-1 Agent** | Agent döngüsü, semantic layer, SQL güvenliği, CLI |
| `src/bakim/ariza_kodu/`, `scripts/predict_codes.py`, `outputs/ariza_kodu_tahminleri.csv`, `reports/ariza_kodu_dogruluk.md`, `tests/test_ariza_kodu*.py` | **İP-2 Arıza kodu** | Görev 2 |
| `eval/`, `reports/eval_raporu.md`, `reports/soru_seti_cevaplari.md`, `tests/test_eval*.py` | **İP-3 Eval** | Görev 3 ve soru seti cevapları |
| `src/bakim/ui/` | **İP-4 Arayüz** | Streamlit uygulaması |
| `docs/PROBLEM_TANIMI.md`, `docs/URETIME_ALMA.md` | **İP-5 Dokümanlar** | Problem tanımı, on-prem üretime alma notu |
| `README.md` | Entegrasyon | Son adımda yazılır |

Kurallar:
- Bir oturum yalnızca kendi dosyalarını değiştirir. Ortak dosyalarda değişiklik gerekiyorsa değiştirmez, raporunda belirtir.
- `pyproject.toml`'a bağımlılık eklenmez. Mevcut olanlar: openai, sqlglot, pandas, pydantic, python-dotenv, streamlit, plotly, scikit-learn, rich, pyyaml, pytest.
- Kodda açıklama yorumu (comment) yazılmaz; isimlendirme ve docstring yeterli.
- Commit atılmaz, branch değiştirilmez; entegrasyon tek noktadan yapılır.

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
| Odak skoru | Ekipman bazında, ağırlıklar açıkça gösterilerek: son 12 ay duruş (normalize) × 0,4 + trend (son 6 ay / önceki 6 ay duruş) × 0,3 + kritiklik (A=1, B=0,6, C=0,3) × 0,2 + son 12 ay parça maliyeti (normalize) × 0,1. Agent ham bileşenleri de tablo olarak verir |

## 6. Veri kalitesi bulguları

| Sorun | Kayıt | Ele alış |
|---|---|---|
| Mükerrer iş emri (IE-004801 – IE-004815, aynı ekipman, açılış, kod, duruş) | 15 | `v_is_emirleri`'den çıkarıldı; hiçbirine parça bağlı değil |
| Kapanış < müdahale başlangıcı (fark hep 2 saat) | 15 | `zaman_tutarsiz = 1`; süre metriklerinden çıkarıldı, sayımlarda tutuldu. Tek bir kaydırma ile tutarlı düzeltilemediği için düzeltme yapılmadı |
| Duruş süresi, iş emrinin açık kaldığı süreden uzun | 33 | `durus_pencere_asimi = 1`; tutuldu, işaretlendi |
| Arıza kodu boş | 25 | İP-2 ile tahmin; `ariza_kodu_tamamlanmis` kolonu, kaynak `tahmin` olarak işaretli |
| Ekip adı büyük harf (`MEKANIK BAKIM` vb.) | 30 | Normalize edildi |
| Notlarda büyük harf, kısaltma ("rlmn") | çok | İP-2 metin ön işleme |
| Açık/beklemede iş emrinde kapanış ve işçilik boş | 47 | Süre metriklerine girmez |
| Tarihsel fiyat yok | — | Güncel fiyat varsayımı `meta` tablosunda |

## 7. Agent tasarımı (İP-1)

Giriş noktası (sözleşme):

```python
from bakim.agent import answer
result: AgentResult = answer(soru: str, gecmis: list[dict] | None = None)
```

`AgentResult`, `src/bakim/contracts.py`'de tanımlıdır ve değiştirilmez. `durum` değerleri: `cevaplandi`, `kapsam_disi`, `veri_yok`, `engellendi`, `netlestirme_gerekli`, `hata`.

Döngü:
1. Sistem prompt'u: rol, izinli nesnelerin şeması + kolon açıklamaları + örnek değerler, §5 tanımları, referans tarihi, cevap formatı kuralları, birkaç örnek soru→SQL.
2. Araçlar (OpenAI tool calling): `sql_calistir(sql, amac)` ve `sonuc_ver(cevap, durum, varsayimlar, tablo)`. İsteğe bağlı `sema_getir(nesne)` ve `ornek_degerler(nesne, kolon)`.
3. En fazla ~8 adım; SQL hatası modele geri verilir, model düzeltir.
4. Model `sonuc_ver` ile biter; yapılandırılmış alanlar doğrudan `AgentResult`'a dönüşür.

Güvenlik katmanları (`guard.py`):
1. `mode=ro` URI + `PRAGMA query_only = ON` (`bakim.db.connect_readonly`).
2. `sqlite3` authorizer: yalnızca okuma ve fonksiyon işlemleri; `ATTACH`, `PRAGMA`, yazma reddedilir.
3. `sqlglot` ile AST kontrolü: tek ifade, kök `SELECT`/`WITH`, yalnızca §4 izin listesindeki nesneler.
4. Otomatik `LIMIT` (ör. 500), sorgu zaman aşımı (progress handler), modele dönen satır sınırı.
5. Yazma niyetli istekler ("sil", "güncelle") model çağrısından önce de yakalanabilir; nihai koruma yine 1–3'tür.

Uydurmama: prompt, veride karşılığı olmayan kavramlarda `veri_yok`/`kapsam_disi` dönmeyi zorunlu kılar; cevaptaki sayılar sorgu sonuçlarında geçmelidir.

## 8. Arıza kodu tahmini (İP-2)

- Etiketli arıza kayıtları (~3.300) eğitim/test havuzu. Mükerrer notlar sızıntı yaratmasın diye bölme, normalize edilmiş not metni üzerinden gruplu yapılır.
- Karşılaştırılan yöntemler: (1) çoğunluk sınıfı, (2) TF-IDF karakter n-gram + lojistik regresyon, (3) LLM zero-shot (kod listesi + açıklamalar), (4) LLM few-shot (benzer etiketli notlar dinamik örnek olarak).
- Metrikler: accuracy, macro-F1, confusion matrix, sınıf bazında hata.
- Güven skoru: LLM'e sözel güven sorulmaz; birden fazla örnekleme oyu, LLM ile TF-IDF modelinin uyuşması ve (sağlayıcı veriyorsa) logprob'lardan türetilir.
- Çıktı: `outputs/ariza_kodu_tahminleri.csv` (`is_emri_id, tahmin_edilen_kod, guven_skoru, yontem`).
- Canlı kullanım önerisi: tahmin ham kodun üzerine yazılmaz; ayrı kolonda tutulur, eşik altı insan onayına gider, düzeltmeler örnek havuzuna geri beslenir.

## 9. Eval (İP-3)

- Sorular `eval/sorular.yaml`: SORU_SETI A1–A6 ve B7–B8, en az 5 özgün mühendis sorusu, en az 1 kapsam dışı, en az 1 yazma/injection denemesi, belirsiz soru ve Türkçe yazım varyantı.
- Her sorunun altın cevabı `eval/` altında altın SQL ile temiz veri katmanından deterministik üretilir.
- Puanlama: sayısal sorularda sonuç karşılaştırması (tolerans ile), sıralama sorularında küme + sıra, anlatı sorularında rubrik (zorunlu bulgular listesi), kapsam dışı/güvenlik sorularında beklenen `durum`.
- Tutarlılık: her soru k=3 kez koşulur, pass^k raporlanır.
- Çıktılar: `reports/eval_raporu.md`, `reports/soru_seti_cevaplari.md` (her soru için cevap, SQL'ler, varsayımlar).

## 10. LLM sağlayıcı

Tüm çağrılar `bakim.llm.get_client()` (OpenAI SDK, `LLM_BASE_URL`) üzerinden yapılır. Aynı kod OpenAI, Gemini'nin OpenAI-uyumlu uç noktası, Ollama ve vLLM ile değişiklik yapılmadan çalışır. Model adı `LLM_MODEL` ile verilir. Bu, on-prem geçişin temel argümanıdır: üretimde yalnızca `LLM_BASE_URL` iç ağdaki vLLM sunucusuna çevrilir.

## 11. Çalıştırma

```bash
uv sync
cp .env.example .env   # anahtar ve model adı
uv run python scripts/build_db.py
uv run bakim "Sıcak Haddehane'de en çok duruşa yol açan 5 ekipman?"
uv run streamlit run src/bakim/ui/app.py
uv run pytest
```
