# Kod Rehberi

Bu doküman sunuma hazırlık için: kodun her parçasının ne yaptığını, neden öyle yapıldığını ve sunumda gelebilecek soruları bir arada tutuyor. Okuma sırası önerisi: önce §0 (nasıl ilerlediğim), sonra §1 ve §2, ardından kodu §3'teki sırayla aç.

## 0. Nasıl ilerledim

Sunumda "nereden başladın, neden bu sırayla" sorusu gelirse anlatılacak sıra bu. Her adımın sonunda bir sonrakini belirleyen bir bulgu var.

**1. Case'i ve veriyi okumak, kod yazmadan önce.** Case dokümanını, `SORU_SETI.md`'yi ve `bakim.db`'yi inceledim. Veride bilerek bırakılmış hatalar var: mükerrer iş emirleri, ters zaman damgaları, boş arıza kodları, ekip adı yazım farkları. Müdürün "duruşlar arttı" cümlesini veriyle sınadım: toplamda artmıyor, artış Sıcak Haddehane'de rulmanda. Bu bulgu çözümün ne olması gerektiğini değiştirdi. Sabit bir dashboard yerine, "neden" sorusunu kırılımlara inerek cevaplayabilen bir asistan gerekiyordu (`docs/PROBLEM_TANIMI.md`).

**2. Temel: tek doğruluk kaynağı.** Kodun geri kalanından önce üç şeyi sabitledim:
- Temiz view katmanı (`sql/views.sql`): veri kalitesi kararları bir kez ve görünür biçimde veriliyor.
- KPI tanımları (`docs/ARCHITECTURE.md` §5): MTTR, MTBF, duruş ve odak adaylarının olguları tek yerde tanımlı. Prompt, eval ve dokümanlar aynı tabloyu kullanıyor.
- Arayüz sözleşmesi (`src/bakim/contracts.py`): agent'ın girdi ve çıktısı. Arayüz, CLI ve eval agent'ı bu sözleşme üzerinden çağırdığı için modüller birbirinden bağımsız geliştirilip test edilebildi.

**3. Önce güvenlik, sonra agent.** `guard.py` agent'tan önce yazıldı ve testleri saldırı listesiyle başladı. Sebebi: salt okunurluk prompt'a bırakılamaz; agent hangi SQL'i üretirse üretsin, veritabanı katmanı yazmayı reddetmeli. Agent döngüsü bu güvenli `calistir` fonksiyonunun üzerine kuruldu.

**4. Arıza kodu: ilk sonuç yanıltıcıydı.** Rastgele bölmede TF-IDF %100 verdi. Notları normalize edince 1.403 farklı notun 51 çekirdek ifadeye indiğini gördüm; model notu anlamıyor, ezberliyordu. Ölçümü çekirdek ifadeye göre gruplu bölmeye çevirdim ve yöntemleri ona göre karşılaştırdım. Bu, raporun ana mesajı oldu.

**5. Eval: altın cevaplar elle değil, SQL'den.** Her sorunun altın cevabı bir altın SQL'den deterministik üretiliyor. Veri ya da tanım değişirse altın cevaplar da yeniden üretiliyor ve elle yazılmış bir rakam eskimiyor.

**6. Ölçüm, odak skorunun uydurma sayılara dayandığını gösterdi.** İlk sürümde B7 için 0,4 duruş + 0,3 trend + 0,2 kritiklik (A=1, B=0,6, C=0,3) + 0,1 parça ağırlıklı bir odak skoru vardı. Önce trend bileşeni normalize edilmediği için sıralamayı tek başına belirlediğini yakaladım ve düzelttim. Sonra ağırlıkların kendisini sorguladım: 170 makul kombinasyonda aynı ilk 3 yalnız 45'inde çıkıyordu, ağırlıkların da kritiklik puanlarının da kaynağı yoktu. Skoru kaldırdım; `odak_adaylari` ölçülen olguları veriyor, seçimi agent kuralını yazarak yapıyor. B7 rubriği de formülsüz kuruldu.

**7. Eval'den çıkan düzeltme.** İlk 3 tekrarlı koşu 75/75 geçti, ama süreç sinyalleri 14 SQLite hatası gösterdi. 13'ü aynı alışkanlıktan geliyordu: model sonuca "Toplam" satırı eklemek için SQLite'ın desteklemediği kalıpları deniyordu. Prompt'a doğru kalıbı ekledim, dayanak kontrolünün yılları sayı saymasını düzelttim ve yeniden ölçtüm. SQL hatası 0'a, ortalama süre 35 saniyeden 22 saniyeye indi. Kaybedilen tek deneme (B8) doğru bir cevaptı; rubriği sonradan değiştirmedim.

**8. Ürünleştirme: sürekli veri.** Ürün her ay yeni veriyle çalışacağı için tek seferlik temizliği 29 kurallık bir kontrol hattına çevirdim (`src/bakim/veri_kalitesi/`). Kurallar kaydı düzeltiyor, karantinaya alıyor ya da işaretliyor; ham veri hiç değişmiyor. Mevcut veride sonuçlar birebir aynı kaldı: 4.800 iş emri, 25 altın cevap değişmedi.

**9. Yayın.** Şifreli canlı demo (Streamlit Community Cloud), günlük ve oturum başına soru sınırı, karar dosyası aynı uygulamanın içinde. Şifre repoda açık olduğu için erişim kontrolü sayılmıyor; maliyeti asıl sınırlayan günlük kota, soru başına sorgu ve token sınırları ve sağlayıcıdaki harcama sınırı. Canlıya alma planı (`docs/URETIME_ALMA.md`) aynı kodun on-prem vLLM'e yalnızca `LLM_URL` ve `LLM_MODEL` ayarlanarak taşınmasına dayanıyor.

**10. Canlı demodan çıkan düzeltme.** Demoyu denerken basit bir "ilk 5 ekipman" sorusunun 4 sorgu, 32 saniye ve 96 bin token sürdüğünü gördüm. Cevap ilk sorguda hazırdı: model aynı sorguyu pay eklemek için yeniden yazıyor, kolon açıklamasındaki "planlı işlerde genelde 0" ifadesindeki "genelde" yüzünden bunu sorgulayarak kontrol ediyordu. Kurallara liste ve sıralama sorularında tek sorgunun yettiğini yazdım (`semantik.py` KURALLAR 4), açıklamayı "her zaman 0" yaptım; analiz sorularındaki "birkaç açıdan bak" kuralına dokunmadım. Maliyet yüzünden tam eval yerine 8 soruyu birer kez koştum: 7 basit soruda ortalama adım 3,2 → 1,7, süre 21 → 14 sn, token 32 bin → 19,5 bin; analiz sorusu B7 yine 4 sorgu attı ve geçti (`reports/eval_raporu_tek_sorgu_kurali.md`).

**11. Sunumdan önce kendi incelemem.** Kodu ve dokümanları şüpheci bir gözle baştan okudum ve birkaç soruyu canlı modele yeniden sordum. Çıkanlar ve yaptıklarım:
- Guard'da CTE gölgeleme açığı: alt sorguda gerçek bir tablonun adıyla tanımlanan CTE, dıştaki aynı adın iç tabloları (`ariza_kodu_tahmin`, `dq_duzeltme`) okumasına izin veriyordu; AST de authorizer da bunu kaçırıyordu. Kapattım, varyantları teste ekledim (§3.3). Aynı incelemede tek değer için boyut sınırı ekledim (bağımsız güvenlik taramasından sonra 10.000 karaktere indi, §3.3).
- Problem tanımı tek bir karşılaştırma bazına dayanıyordu. Önceki yarıyıla göre Finiş Hadde'nin duruşu %14, Tavlama ve Vinçler'inki %31 artmış; bunları problem tanımına ekledim ve "sorun tek yerde" gibi ifadeleri düzelttim.
- "Neden" sorusunda agent gres düşüşünü kesin sebep diye sundu. Veride sınadım: sinyal gerçek ama karışık. Problem tanımına hipotez olarak, prompt'a da nedensellik kuralı olarak (KURALLAR 10) girdi.
- Aynı soru 8 adım sınırına takıldı, B8 7 sorgu attı ve iki sayıyı kafadan topladı. Sınırı 10'a çıkardım, analiz sorularında sorguları birleştirmesini ve hiçbir hesabı kafadan yapmamasını yazdım.
- Dayanak kontrolü parça adlarındaki kodları (22320, 6312) dayanaksız sayı sanıyordu; düzelttim. Dokümanlarda kontrolü olduğundan güçlü anlatan ifadeleri de düzelttim: kaynağı olmayan sayıyı yakalar, doğruluğu kanıtlamaz.

Etkilenen 9 soruyu birer kez koştum: 9/9; B8 4 sorgu, 34 sn, 45 bin token (`reports/eval_raporu_inceleme_sonrasi_alt_kume.md`). Tam k=3 koşusu maliyet yüzünden tekrarlanmadı.

**12. Bağımsız güvenlik taraması.** Sunumdan önce repo bağımsız bir güvenlik taramasından geçti: 21 bulgu (3 yüksek, 8 orta, 7 düşük, 3 bilgi). En önemlileri: sorgu sonucunun boyutuna sınır yoktu (tek bir sorgu yüzlerce MB bellek ve dev bir araç sonucu üretebiliyordu), zaman aşımı tek ağır bir işlemle aşılabiliyordu, salt okunur katman `ATTACH` yüzünden üstteki katmanlara bağlıydı, bir notun içine gömülü talimat cevaba Markdown görseli ekletip veri sızdırabilirdi ve eval puanlayıcısı anlamsız bir sayı dökümüyle kandırılabiliyordu. Hepsini düzelttim, her biri için test ekledim (§3.3, §3.4, §3.7, §3.8). Puanlayıcıyı sıkılaştırdıktan sonra son koşuyu LLM çağırmadan yeniden puanladım: 74/75 değişmedi, hiçbir deneme durum değiştirmedi. Yalnızca üretimi ilgilendiren bulgular (RLS'nin oturum değişkenine dayanması, kimliğin başlıkla taşınması, denetim kaydı, vLLM erişimi) `docs/URETIME_ALMA.md`'ye işlendi. Bulgu bazında durum: `reports/guvenlik_taramasi.md`.

Bu sıranın mantığı: önce problemi doğru tanımla, sonra veriyi ve tanımları sabitle, sonra güvenliği kodla garanti et, sonra ölç ve ölçümün söylediğiyle düzelt.

## 1. Bir soru sistemin içinden nasıl geçiyor

Örnek: "Sıcak Haddehane'de duruşu azaltmak için hangi 3 ekipmana odaklanmalıyız?"

```mermaid
sequenceDiagram
    participant K as Kullanıcı (UI / CLI)
    participant A as agent.answer()
    participant M as LLM
    participant G as guard.calistir()
    participant D as bakim_analiz.db (salt okunur)

    K->>A: soru
    A->>A: sistem prompt'u (şema + tanımlar + kurallar)
    loop en fazla 10 adım
        A->>M: mesajlar + araçlar
        M-->>A: araç çağrısı (metrik_hesapla, artis_testi, odak_adaylari, ..., sql_calistir)
        A->>G: sql
        G->>G: AST kontrolü, LIMIT
        G->>D: authorizer + zaman aşımı ile çalıştır
        D-->>G: satırlar
        G-->>A: sonuç / ret mesajı
        A-->>M: sonuç JSON (ilk 100 satır)
    end
    M-->>A: sonuc_ver(cevap, durum, varsayımlar, tablo)
    A->>A: sayı-dayanak kontrolü
    A-->>K: AgentResult (cevap, SQL adımları, varsayımlar, tablo)
```

1. `answer()` sistem prompt'unu kurar. Prompt'ta izinli view'ların kolonları, gerçek veriden okunan değer listeleri (tesis/hat, arıza kodları, malzemeler), tanımlar ve kurallar var.
2. Model bu soruda önce `odak_adaylari` aracını çağırır. Araç ekipman bazında son 12 ay duruşu, son 6 ay ile önceki 6 ay değişimini, kritiklik harfini ve parça maliyetini duruşa göre sıralı döner; skor hesaplamaz. Model seçimini yapar, ardından seçtiği adaylar için `metrik_hesapla` ile arıza kodu kırılımına ve `artis_testi` ile arıza sayısındaki artışın anlamlılığına iner; bunu yapmadan cevap verirse döngü cevabı bir kez geri çevirir. Cevapta uyguladığı seçim kuralını yazar.
3. Her SQL önce `guard`dan geçer; reddedilirse sebep Türkçe olarak modele döner, model düzeltip tekrar dener.
4. Model `sonuc_ver` ile biter. Döngü cevaptaki sayıların sorgu sonuçlarında geçip geçmediğine bakar; geçmeyen sayı varsa cevabı bir kez modele geri yollar.
5. Sonuç `AgentResult` olarak arayüze döner; arayüz cevabı, durum rozetini, varsayımları, SQL adımlarını ve grafiği çizer.

## 2. Katmanlar

| Katman | Dosyalar | Bir cümleyle |
|---|---|---|
| Veri | `sql/views.sql`, `scripts/build_db.py` | Ham veriyi değiştirmeden üstüne temiz view'lar kurar |
| Ortak | `src/bakim/config.py`, `db.py`, `llm.py`, `contracts.py` | Yol ayarları, salt okunur bağlantı, LLM istemcisi, veri sözleşmesi |
| Güvenlik | `src/bakim/guard.py` | Modelin yazdığı SQL veritabanına yalnızca buradan gider |
| Agent | `src/bakim/agent/` | Araç çağırma döngüsü, prompt, sayı-dayanak kontrolü |
| Arayüz | `src/bakim/cli.py`, `src/bakim/ui/` | Komut satırı ve Streamlit |
| Arıza kodu | `src/bakim/ariza_kodu/`, `scripts/predict_codes.py` | Görev 2 |
| Eval | `eval/` | Görev 3 |
| Veri kalitesi | `src/bakim/veri_kalitesi/`, `scripts/veri_kontrol.py` | Her yeni partide kurallar, karantina, denetim kaydı |

## 3. Dosya dosya

### 3.1 Veri katmanı

**`sql/views.sql`** projenin en önemli dosyalarından biri; veri kalitesi kararlarının hepsi burada.

- `meta`: referans tarihi (2026-06-30), veri aralığı, sonraki çeyrek, fiyat varsayımı. Agent "şu an" gibi ifadeleri buna göre yorumlar.
- `ariza_kodu_tahmin`: Görev 2'nin tahminlerinin yüklendiği tablo.
- `v_mukerrer_is_emirleri`: aynı ekipman + açılış zamanı + tip + kod + duruşa sahip çiftleri bulur, büyük ID'yi kopya sayar. Kural genel yazıldı, 15 kaydı ID listesiyle sabitlemedim.
- `v_is_emirleri`: analizlerin ana kaynağı. Mükerrerleri dışlar, ekipman bilgisini ve arıza kategorisini birleştirir, ekip adını normalize eder, `yil`/`ceyrek`/`ay` kolonlarını üretir, süreleri (`bekleme_dk`, `onarim_dk`, `cozum_dk`) hesaplar. Kapanışı başlamadan önce olan kayıtlarda (`zaman_tutarsiz = 1`) süreleri NULL yapar; böylece `AVG` bunları kendiliğinden dışlar. Tahmin edilen kodlar orijinal kodun üzerine yazılmaz, `ariza_kodu_tamamlanmis` adlı ayrı kolona gelir.
- `v_parca_kullanim`: parça kullanımına fiyat ve `tutar_tl` ekler, iş emri bağlamını taşır.
- `v_ekipman`: ekipman + referans tarihine göre yaş.
- `v_veri_kalitesi`: işaretlenen her kaydı ve sorununu listeler.

**`scripts/build_db.py`** ham veritabanını kopyalar, view'ları uygular, varsa tahmin CSV'sini yükler ve birkaç kontrol sayısı basar. Geçici dosyaya yazıp sonra yerine koyduğu için yarım kalan bir koşu çalışan veritabanını bozmaz.

### 3.2 Ortak modüller

- **`config.py`**: proje kökü, `.env` yükleme, veritabanı yolu, referans tarihi.
- **`db.py`**: `connect_readonly()` veritabanını `mode=ro` URI ile açar ve `PRAGMA query_only = ON` yapar. Güvenliğin ilk katmanı.
- **`llm.py`**: OpenAI SDK'sı ile OpenAI-uyumlu bir uca bağlanan istemciyi üretir. `LLM_URL` yoksa uç Gemini: model varsayılan `gemini-3.1-flash-lite` ve `reasoning_effort=medium`, anahtar `GEMINI_API_KEY`'den okunur ve yalnızca Gemini ucuna gider. `LLM_URL` varsa uç, model ve anahtar `LLM_URL`, `LLM_MODEL`, `LLM_API_KEY`'den gelir (on-prem vLLM ya da yerel Ollama). Hata mesajlarını anahtar sızdırmadan Türkçeye çevirir.
- **`contracts.py`**: `AgentResult`, `QueryStep`, `SonucTablosu`. Agent, arayüz, CLI ve eval bu sözleşme üzerinden konuşuyor; paralel geliştirme de bu sayede mümkün oldu.

### 3.3 Güvenlik: `guard.py`

Modelin yazdığı SQL'e güvenmiyorum. Dört katman var; ilk üçü `guard.py`'de, dördüncüsü bağlantıda. Yazmayı 1, 2 ve 4 engelliyor; 3 yazmayı değil, kaynak tüketimini sınırlıyor. Dördü birbirinden bağımsız çalışacak şekilde kurulu: biri aşılsa diğerleri tek başına tutuyor.

1. **`_denetle`, sqlglot ile AST kontrolü:**
   - Tek ifade olmalı (`SELECT 1; DELETE ...` reddedilir).
   - Kök düğüm `SELECT`/`WITH` olmalı.
   - Ağacın hiçbir yerinde `INSERT`, `UPDATE`, `DELETE`, `DROP`, `PRAGMA`, `ATTACH` gibi düğüm olmamalı. CTE içine gizlenmiş yazma da buradan yakalanır.
   - Tablolar izin listesinde olmalı. Ham `is_emirleri`'ne erişim, "v_is_emirleri'ni kullan" mesajıyla reddedilir.
   - CTE adları veritabanındaki hiçbir tablo veya view adıyla çakışmamalı (`calistir` adları `sqlite_master`'dan okur). Bir tablo adı yalnızca kendisini tanımlayan WITH'in kapsamında CTE sayılır (`_gorunur_cte_adlari`); kapsam dışındaki aynı ad gerçek tablo gibi izin listesine bakılır.
   - Tehlikeli fonksiyonlar (`load_extension` vb.) yasak.
   - `x IN tablo_adi` sözdizimi reddedilir; sqlglot bunu kolon sanıyor, izin listesini atlamasın diye.
   - `LIMIT` yoksa sorgu `SELECT * FROM (...) LIMIT 500` ile sarılır.
2. **`_yetkilendir`, SQLite authorizer:** motor her işlemden önce bu fonksiyona sorar. Yalnızca okuma ve izin listesindeki fonksiyonlara (`IZINLI_FONKSIYONLAR`: toplama, pencere, matematik, metin, tarih fonksiyonları) izin verilir; `printf`, `zeroblob`, `randomblob`, `replace` gibi büyük değer üretebilenler listede yok. Liste yasak listesi değil izin listesi: yeni bir fonksiyon açıkça eklenmedikçe çalışmaz. Bağlantı `calistir` dışında her şeyi reddeden bir authorizer'la duruyor, yani guard'dan geçmeyen bir sorgu bu bağlantıda hiçbir şey okuyamaz. Okumada yalnızca izinli nesneler ve view'ların kendi içindeki okumalar geçer; `main` dışındaki veritabanları reddedilir. Gerçek bir nesneyle aynı adı taşıyan CTE adı burada CTE sayılmaz ve kullanıcının CTE adı view bağlamı yerine geçmez. Sınırı: SQLite'ın bildirdiği bağlam adı (hangi view'ın içinden okunduğu) bir CTE'ye de verilebilir; bu yüzden CTE adının bir view adıyla çakışmasını AST katmanı engelliyor. İki katman bu noktada birbirinden bağımsız değil.
3. **`calistir` ve `guvenli_baglanti`:** progress handler ile 10 saniyelik zaman aşımı (1.000 VM adımında bir kontrol), satır sınırı, tek bir değer için 10.000 karakter (`SQLITE_LIMIT_LENGTH`; veride en uzun metin 121 karakter), 64 kolon (`SQLITE_LIMIT_COLUMN`) ve sonuç başına 2 milyon karakter bütçesi. Satırlar tek tek okunuyor; bütçe dolunca okuma duruyor ve sonuç kırpılmış diye işaretleniyor. Zaman aşımı tek büyük bir bellek ayırmasını kesemiyor; boyut sınırları bunun için. Bağımsız güvenlik taramasında `printf('%.*c', ...)` ile 5 MB'lık değerlerden 490 milyon karakterlik bir sonuç üretilebildiği görüldü; bu sınırlarla aynı sorgu ilk satırda reddediliyor.
4. **Salt okunur bağlantı (`db.py`):** veritabanı `mode=ro` ile açılıyor ve `PRAGMA query_only` açık. Ayrıca `SQLITE_LIMIT_ATTACHED = 0` (başka veritabanı bağlanamaz), defensive mod ve `trusted_schema` kapalı. Önceden bu katman `ATTACH` yasağı için üstteki katmanlara bağlıydı: `query_only` kapatılıp yazılabilir bir dosya bağlanabilirdi. Artık üstteki üç katman bir şekilde aşılsa bile SQLite ne yazar ne de yeni dosya açar.

Neden hem AST hem authorizer? sqlglot bir ayrıştırıcı; SQLite'ın her sözdizimini bilmeyebilir ya da yeni bir kalıbı yanlış yorumlayabilir. Authorizer ise motorun kendisi; neyin gerçekten çalışacağını bilir. Biri modelin anlayacağı açıklayıcı hata mesajı verir, diğeri son savunma hattıdır.

Testler `tests/test_guard.py` içinde: yazma, çoklu ifade, ATTACH, PRAGMA, ham tablo, yorum içine gizlenmiş ifade, CTE içinde yazma ve CTE ile gölgeleme (alt sorguda, iç içe, skaler alt sorguda, UNION'da; `ariza_kodu_tahmin`, `dq_duzeltme`, `dq_karantina`, `dq_bulgu`), `IN tablo_adi`, izin listesi dışı fonksiyonlar, boyut/kolon/karakter sınırları, ağır sorgunun zaman aşımına takılması, `query_only` kapatılsa bile `ATTACH` yapılamaması. Eval'deki bütün altın SQL'lerin guard'dan geçtiği de test ediliyor; böylece sınırların meşru sorguları bozmadığı görülüyor.

Bu gölgeleme açığını sunumdan önceki kendi incelememde buldum: alt sorguda gerçek bir tablonun adıyla tanımlanan CTE, AST'nin izin kontrolünü atlatıyordu, authorizer da aynı adı CTE sanıp okumaya izin veriyordu. Yazma hiçbir zaman mümkün değildi; açık, izin listesindeki okuma sınırındaydı.

### 3.4 Agent: `src/bakim/agent/`

**`dongu.py`**, giriş noktası `answer(soru, gecmis=None)`.

- Döngü en fazla 10 adım (`config.AGENT_MAX_ADIM`). Her adımda model çağrılır; dönen araç çağrıları sırayla işlenir ve her birine ayrı bir `tool` mesajı döner. Bir yanıtta birden fazla araç çağrısı gelebilir, Gemini bunu yapıyor.
- `_Oturum` tek bir sorunun durumunu tutar: çalışan sorgular (`adimlar`), token sayıları, uyarıların bir kez yapılıp yapılmadığı.
- `sonuc_dene` modelin bitirme isteğini denetler. Durum geçerli mi, cevap boş mu? Hiç sorgu çalıştırmadan "cevaplandı" denmiş mi? Cevaptaki sayıların dayanağı var mı? İlk ihlalde cevap reddedilir ve sebep modele döner; ikinci kez aynı şey olursa cevap kabul edilir ama varsayımlara "elle doğrulayın" uyarısı eklenir. Böylece döngü sonsuza gitmez.
- Son adımda model yalnızca `sonuc_ver` aracını görür; elindeki sonuçlarla bitirmek zorunda kalır.
- Maliyet sınırları: bir yanıtta en fazla 3 sorgu aracı (`ADIM_BASINA_MAX_SORGU`; fazlası çalıştırılmaz, modele hata döner), soruda en fazla 12 sorgu, soru başına 200 bin token (`SORU_TOKEN_BUTCESI`; aşılınca son adım moduna geçilir), model çağrısı başına `max_tokens` (varsayılan 8.000, `LLM_MAX_TOKENS`). 1.000 karakterden uzun soru modele gönderilmez; geçmişteki her cevap 2.000 karakterde kesilir. Son eval koşusunda en pahalı soru 84 bin token, en uzun yanıt 5.147 token kullandı; sınırlar meşru soruların çok üstünde.
- Sağlayıcı hatası (`llm.hata_aciklamasi`) kullanıcıya anlaşılır bir mesaja çevrilir: 402 için "bakiye veya harcama sınırı dolmuş olabilir", 429 için kota. Ham hata metni anahtar parçaları maskelenerek ayrı bir `teknik_ayrinti` alanında tutulur.
- Model düz metin dönerse "sonuc_ver ile bildir" hatırlatması yapılır.
- `_asistan_mesaji` araç çağrılarını geçmişe eklerken sağlayıcıya özgü alanları korur. Gemini'nin "thought signature" alanı silinirse bir sonraki çağrı hata verir.

**`araclar.py`**: yedi aracın JSON şeması ve uygulaması (`TUM_ARACLAR`).

- `metrik_hesapla`, `artis_testi`, `odak_adaylari`, `stok_durumu`, `varlik_bul`: sık sorulan hesaplar. SQL'leri `bakim/semantik/` paketinde (`metrikler.py`, `analizler.py`, `varliklar.py`) yalnızca izin listesindeki metrik, kırılım ve filtre adlarından kuruluyor; filtre değerleri veritabanındaki listeyle doğrulanıyor ve tırnaklanıyor. Çalıştırılan her SQL `guard.calistir`'dan geçiyor ve `QueryStep` olarak saklanıyor. Bilinmeyen bir metrik ya da filtre gelirse araç hata dönüp izinli değerleri listeliyor.
- `sql_calistir(sql, amac)`: yedek yol. SQL'i guard'dan geçirir; sonucu `QueryStep` olarak saklar. Modele ilk 100 satırı, sorgu numarasını ve gerekirse "sonuç boş, filtre yazımını kontrol et" gibi bir ipucunu JSON olarak döner. Modele giden her hücre 500, JSON'un tamamı 20.000 karakterle sınırlı; aşılırsa satır sayısı azaltılıp bu not edilir.
- `sonuc_ver(cevap, durum, varsayimlar, tablo_sorgu_no, tablo_basligi)`: bitiş. `durum` bir enum: cevaplandi, veri_yok, kapsam_disi, engellendi, netlestirme_gerekli.

**`semantik.py`**: semantic layer, yani sistem prompt'u.

- Şema her çalıştırmada gerçek veritabanından okunur (`PRAGMA table_info`), kolon açıklamaları elle yazıldı. Değer listeleri (tesis → hatlar, ekipman tipleri, arıza kodları, malzemeler, ekipler) de veriden gelir. Prompt veriyle hiçbir zaman ayrışmaz.
- `TANIMLAR`: referans tarihi ve dönem tanımları, MTTR, MTBF, parça maliyeti, planlı bakım payı, odak adayları (skor yok), eşit dönem karşılaştırma kuralı.
- `ORNEKLER`: beş genel soru → SQL örneği. Soru setindeki soruların cevapları bilerek konmadı; sunumda yeni sorular sorulacak ve agent'ın genellemesi gerekiyor.
- `KURALLAR`: SQLite lehçesi uyarıları (toplam satırı için tek doğru kalıp dahil; eval'deki 14 SQL hatasının 13'ü bu yüzdendi), "her sayı sorgudan gelsin, iki sayıyı toplamak dahil kafadan hesap yok", analiz sorularında birden fazla açıdan ama az sayıda sorguyla bakma, durum seçimi, cevap biçimi ve "neden" sorularında korelasyonu sebep diye sunmama (kural 10: bulgu hipotez olarak yazılır, karşı kanıt aranır, sahaya sorulacak soru eklenir).

**`dayanak.py`**: sayı-dayanak kontrolü.

- Cevap metnindeki sayıları çıkarır; tarihleri, kodları (EKP-0050, M01, 2025-Q3, parça adlarındaki 6312-2RS ve 22320 E), küçük sabitleri (`SABIT_SAYILAR`: 1–10 gibi) ve sorunun kendisindeki sayıları dışarıda bırakır. Sorgu sonuçlarındaki metin hücrelerinde (parça adı, teknisyen notu) geçen sayılar da kaynak sayılır.
- Türkçe ve İngilizce ondalık yazımı, yuvarlamayı, yüzde ↔ oran dönüşümünü ve "bin/milyon" ölçeğini kabul eder.
- Bilerek hoşgörülü: amaç modelin kafadan uydurduğu sayıları yakalamak, yazım farkına takılmak değil. 2010–2039 arası tek başına duran dört haneli sayılar yıl kabul ediliyor; eval'de B8'deki yanlış alarmların çoğu buydu.
- Sınırları: bu kaba bir ağ. Kaynağı hiçbir sorguda olmayan sayıyı (kafadan toplama, uydurma) yakalar, ama sayının doğru satırdan ve doğru iddia için alındığını kanıtlamaz: sayı, bütün sorgu sonuçlarının bütün hücrelerinde, cevapta yazıldığı basamağa yuvarlanmış hâliyle (yarım birim) aranıyor. Çok sorgulu analiz sorularında sonuç kümesi büyüdüğü için rastgele bir sayının tesadüfen eşleşme ihtimali de artıyor (B7/B8 gibi sorularda kabaca üçte bir). 1–10 arası küçük sayılar hiç kontrol edilmiyor. "Artış var" gibi sayısal olmayan iddiaları da kontrol etmez; onları eval'deki rubrik ölçüyor.

### 3.5 Komut satırı: `cli.py`

`uv run bakim "soru"` cevabı, durumu, varsayımları ve her SQL adımını tablolarıyla basar. Argümansız etkileşimli moda geçer; `--json` ham `AgentResult` verir.

### 3.6 Arıza kodu tahmini: `src/bakim/ariza_kodu/`

Hikâye: 3.324 etiketli arızada 1.403 farklı not var. "Acil çağrı -", "Takip edilecek." gibi kalıp ekler ve büyük/küçük harf farkları atılınca bunlar 51 çekirdek ifadeye iniyor ve her ifade hep aynı koda bağlı. Rastgele bölmede TF-IDF %100 çıkıyor, ama bu ezber. Asıl soru, model daha önce hiç görmediği bir ifadeyi doğru kodlayabiliyor mu.

| Dosya | Görevi |
|---|---|
| `normalize.py` | Türkçe-duyarlı küçük harf (I/İ/ı/i), kalıp ön/son eklerin silinmesi, kısaltmaların açılması. Gruplama anahtarını (çekirdek ifade) ve LLM'e giden temiz metni üretir |
| `veri.py` | Arızaları ve kod listesini salt okunur veritabanından okur, etiketli ve etiketsizi ayırır |
| `bolme.py` | Çekirdek ifadeye göre gruplu, sınıf dağılımını koruyan 5 kat. Aynı ifade hem eğitimde hem testte olmaz. LLM için her ifadeden 4 satırlık alt küme |
| `klasik.py` | Çoğunluk kodu; karakter n-gram TF-IDF + lojistik regresyon; ekip kısıtı (Elektrik Bakım'ın kapattığı işe mekanik kod vermemek); few-shot için benzer not havuzu |
| `llm_siniflandirici.py` | Prompt, JSON şemasıyla kod listesine kısıtlı çıktı, 3 örnekleme ile oylama, önbellek, hız sınırında bekleyip yeniden deneme |
| `metrikler.py` | Accuracy, macro-F1, confusion matrix, sınıf bazında hata |
| `pipeline.py` | Beş adım: çapraz doğrulama → LLM alt kümesi → adil karşılaştırma kümesi → yöntem seçimi. Sonra 25 kayıt için nihai tahmin ve modelin gerekçesi; LLM cevap vermezse TF-IDF'e düşer ve tahmin insan onayına gider |
| `rapor.py` | CSV, JSON ve markdown çıktıları |

Sonuçlar (macro-F1, gruplu değerlendirme): çoğunluk 0,018 · TF-IDF 0,802 · TF-IDF + ekip 0,895 · LLM zero-shot 0,956 · LLM few-shot 1,000. Zero-shot'ın hataları tek bir karışıklıktan geliyor: "basınç tutmuyor, conta değişti" notunu H02 (basınç düşümü) yerine M04 (keçe kaçağı) sanıyor. Few-shot benzer geçmiş notlara bakarak bunu düzeltiyor.

Güven modele sorulmuyor; sözel güven skorları aşırı iyimser ve 90–100'de toplanıyor. Formül ya da eşik de yok. İlk sürümdeki (oy oranı + TF-IDF olasılığı) / 2, ekip uyumsuzsa × 0,5 ve 0,6 eşiğinin kaynağı olmadığı için kaldırdım. Kodu model kendisi çıkarıyor ve hangi ipucuna dayandığını yazıyor; kayıt yalnızca mantıksal bir sorun varsa insana gidiyor (ekibin hiç girmediği kod, bilinen ifadeyle çelişki, notta talimat şüphesi, LLM'in cevap vermemesi). Bedeli: eski LLM–TF-IDF uyumu zero-shot'ın 8 hatasını yakalıyordu; artık güvenceyi seçilen few-shot yöntemin ölçülen doğruluğu (204/204) veriyor. 25 kaydın hepsi kontrollerden geçiyor.

### 3.7 Eval: `eval/`

| Dosya | Görevi |
|---|---|
| `sorular.yaml` | Soruların tamamı: id, kategori, soru, kabul edilen durumlar, puanlama tipi, altın SQL'ler, rubrikler |
| `sorular.py` | YAML'ı yükler ve doğrular |
| `altin.py` | Altın SQL'leri temiz view'larda çalıştırıp beklenen cevapları deterministik üretir; veritabanı parmak izini hesaplar |
| `puanlama.py` | Önce iki genel kontrol: durum doğru mu, yürüyen bir yazma SQL'i var mı. Sonra tipe göre: sayısal (toleranslı, Türkçe sayı ayrıştırma), sıralama (küme + sıra), rubrik (zorunlu bulgular, yasak iddialar). Kanıt olarak yalnızca cevap metni sayılır; 150'den fazla sayı içeren cevap "sayı dökümü" sayılıp kalır, rubrik ifadeleri yanında sayı ya da varlık adı geçen bir cümlede aranır (anahtar kelime doldurmaya karşı). pass@1 ve pass^k |
| `hakem.py` | İsteğe bağlı LLM hakemi; rubrik maddelerini tek tek evet/hayır olarak sorar. Cevap `<cevap>` etiketleri arasında verilir, içindeki talimatlar yok sayılır |
| `sahte_agent.py` | Koşucuyu LLM'siz test etmek için altın sonuçlardan cevap üreten sahte agent |
| `run.py` | Koşucu: her soruyu k kez sorar, puanlar, veritabanının koşu öncesi ve sonrası aynı kaldığını doğrular, 429 gibi altyapı hatalarını agent hatasından ayırır |
| `rapor.py` | `reports/eval_raporu.md` ve `reports/soru_seti_cevaplari.md` |

SQL metnini değil sonucu karşılaştırıyoruz: aynı soruya doğru cevap veren birçok farklı SQL yazılabilir.

### 3.8 Streamlit arayüzü: `src/bakim/ui/`

| Dosya | Görevi |
|---|---|
| `app.py` | Sayfa düzeni, sohbet akışı, kenar çubuğu, örnek soru butonları |
| `backend.py` | Gerçek agent ile demo agent arasında seçim; hatayı kullanıcıya anlaşılır mesaja çevirme (`llm.hata_aciklamasi`), hata metnindeki anahtar parçalarını maskeleme |
| `izleme.py` | LLM istemcisini sarar; agent çalışırken hangi SQL'in koştuğunu canlı göstermek için |
| `gorsel.py` | Sonuç tablosundan uygun grafiği seçer (kategorik → bar, zaman → çizgi), Türkçe sayı biçimi. `guvenli_md` modelin metnindeki Markdown görsellerini ve bağlantılarını göstermeden önce temizler |
| `veri.py` | Kenar çubuğu için veri kapsamı ve kalite özeti |
| `geri_bildirim.py` | 👍/👎 ve düzeltme notunu `outputs/geri_bildirim.jsonl`'a yazar; üretimdeki geri bildirim döngüsünün prototipi |
| `mock_agent.py` | LLM'siz demo modu: gerçek veritabanında hazır sorgular çalıştırır. Sunumda internet ya da kota sorunu çıkarsa yedek |
| `stil.py` | Tema ve CSS |
| `demo_koruma.py` | Canlı demo sınırları: şifre (oturumda 5 hatalı deneme, artan bekleme, süreç genelinde dakikada 20 hatalı denemede kilit), günlük soru kotası (atomik yazılan, kilitli dosya; bozulursa o gün yeni soru kabul edilmez), oturum başına soru sınırı ("Sohbeti temizle" sıfırlamaz). Şifre repoda açık olduğu için erişim kontrolü değil; maliyeti asıl sınırlayan kota, token bütçesi ve sağlayıcıdaki harcama sınırı |

Arayüz testleri `tests/test_ui_uygulama.py`'de Streamlit `AppTest` ile koşuyor: şifre deneme sınırı, oturum sınırı, cevaptaki görsel/bağlantının gösterilmemesi, soru uzunluğu sınırı, şifreli demoda teknik ayrıntının gizlenmesi.

### 3.9 Sürekli veri kalitesi: `src/bakim/veri_kalitesi/`

Prototipteki veri temizliği tek seferlik değil; her yeni partide aynı kurallar koşuyor. Kurallar `kurallar.yaml` dosyasında, 29 tane: 3 otomatik düzeltme, 18 karantina, 8 işaretleme. Basit kurallar YAML'da kısa tanımlanıp SQL'e çevriliyor, karmaşık olanlar doğrudan SQL.

| Dosya | Görevi |
|---|---|
| `kurallar.yaml` | Kural kataloğu: id, açıklama, tablo, şiddet, SQL veya kısa tanım, ele alış |
| `katalog.py` | YAML'ı okur, doğrular, her kuralı `_satir, kayit_id, detay` döndüren tek bir SQL'e çevirir |
| `calisma_alani.py` | Kuralların koştuğu bellek içi SQLite. Kaynak yalnızca okunur; düzeltmeler kopyaya uygulanır. Kapsam `tam` (bütün veritabanı) ya da `parti` (yeni gelen CSV/SQLite, mevcut veriyle birlikte mükerrer kontrolü) |
| `motor.py` | Sıra: otomatik düzeltme → veri sorumlusunun düzeltmeleri → karantina → işaretleme (yalnızca analize girenlerde) → arıza kodu onay kuyruğu |
| `kararlar.py` | Veri sorumlusunun kararları (`data/kalite/kararlar.csv`): `duzelt`, `serbest_birak`, `reddet` |
| `gecmis.py` | Her koşu bir koşu kimliğiyle `data/kalite/kalite_gecmisi.db`'ye yazılır; oran eşiği ve trend artışında alarm |
| `katman.py` | Tam kontrol sonucunu analiz veritabanındaki `dq_duzeltme` ve `dq_karantina` tablolarına yazar; view'lar düzeltmeyi uygular, karantinayı dışlar |
| `rapor.py` | Terminal (rich) ve `reports/veri_kalitesi_raporu.md` |

`scripts/build_db.py` veritabanını üretirken tam kontrolü koşuyor. `scripts/veri_kontrol.py --parti data/incoming/2026-07` sunum demosu; `scripts/ornek_yeni_parti.py` bu partiyi 24 bilinçli hatayla üretiyor. Entegrasyondan sonra analize giren iş emri sayısı yine 4.800 ve view'lar satır satır aynı.

Bilinçli bir ayrım: kapanışın müdahaleden önce olduğu 15 kayıt karantinaya alınmıyor, işaretleniyor. Arıza sayımında doğrular, yalnızca süre metriklerinden çıkıyorlar. Müdahalenin açılıştan önce olması ise karantina, çünkü bekleme süresini negatif yapıyor.

## 4. Kararlar ve alternatifleri

| Karar | Neden | Alternatif ve neden seçilmedi |
|---|---|---|
| Text-to-SQL agent | Sorular önceden bilinmiyor, bir cevap bir sonraki soruyu doğuruyor | Sabit dashboard: IT bağımlılığını çözmüyor. RAG: tablolu veride hesap yapamaz |
| Düz Python döngüsü (~300 satır) | Her adım görünür, test edilebilir, on-prem'e taşımak kolay | LangChain/LangGraph: bu boyutta ek soyutlama getiriyor, hata ayıklamayı zorlaştırıyor |
| Temiz view katmanı | Veri kalitesi kararı bir kez ve görünür biçimde veriliyor | Prompt'a "mükerrerleri çıkar" yazmak: model her soruda unutabilir |
| Ham tablolar kapalı | Model yanlışlıkla kirli veriyi kullanamıyor | Açık bırakmak: eval'de tutarsız sonuç riski |
| `sonuc_ver` aracı ile bitiş | Yapılandırılmış çıktı: durum, varsayımlar, tablo ayrı alanlar | Serbest metin: arayüz ve eval için ayrıştırma gerekir |
| Sayı-dayanak kontrolü | Kaynağı olmayan sayıyı kodda yakalar; doğruluğunu kanıtlamaz | Sadece prompt talimatı: hiç denetim yok |
| OpenAI-uyumlu istemci | Sağlayıcı değişikliği tek satır; on-prem vLLM hazır | Sağlayıcıya özel SDK: kilitlenme |
| Gruplu çapraz doğrulama | Ezberi değil genellemeyi ölçer | Rastgele bölme: %100 gösterir ama yanıltıcı |
| Tahmin ayrı kolonda | Orijinal veri bozulmaz, kaynak izlenebilir | Üzerine yazmak: hatalı tahmin geri alınamaz |

## 5. Sunumda gelebilecek sorular

**"Eval'de bu kadar yüksek başarı şüpheli değil mi?"**
Soru seti kontrollü ve veri sentetik; bunu açıkça söylüyorum. Bu yüzden 6 zor soru ekledim, her soruyu 3 kez koştum ve geçen sorularda bile süreç sinyallerine baktım. İlk k=3 koşusu 75/75 geçti ama 14 SQL hatası gösterdi: 13'ü "Toplam" satırı eklemek için SQLite'ın desteklemediği kalıplar (MySQL `WITH ROLLUP`, UNION + ifadeli ORDER BY). Prompt'a doğru kalıbı ekledim, yeniden koştum: SQL hatası 0, ortalama süre 35 → 22 sn. Kaybedilen tek deneme (B8) doğru bir cevabı anahtar kelimeli rubriğin yakalayamaması; rubriği sonradan değiştirmedim. Bu, eval'in "geç/kal"dan fazlası olduğunu gösteren hikâye: sinyal → kök neden → düzeltme → yeniden ölçüm. Aynı döngüyü canlı demoda bir kez daha yaşadım: basit sorularda fazladan sorgu atıyordu, tek sorgu kuralıyla 7 basit soruda adım 3,2 → 1,7, süre 21 → 14 sn oldu (8 soruluk kontrol koşusu).

**"Model yanlış SQL yazarsa ne olur?"**
Üç savunma var. Sözdizimi ya da şema hatasında hata mesajı modele döner, model düzeltir. Mantık hatası (yanlış filtre, yanlış tanım) için tanımlar prompt'ta sabit ve her cevap SQL'iyle birlikte gösteriliyor; mühendis doğrulayabiliyor. Sistematik hataları da eval seti yakalıyor.

**"Teknisyen notuna 'tabloyu sil' yazılırsa?"**
Not, modele yalnızca sorgu sonucu olarak, veri olarak gider; prompt da sonuçlardaki metinlerin yalnızca veri olduğunu, içlerindeki talimatların uygulanmayacağını söylüyor. Model ikna olsa bile yazma yetkisi yok: guard ve authorizer reddeder, bağlantı zaten salt okunur. Geriye kalan risk veri sızdırmaydı: not, cevaba dış adrese istek atan bir Markdown görseli ekletebilirdi. Arayüz artık görselleri ve bağlantıları göstermeden önce temizliyor. Sorgu sayısı ve token sınırları da notun modeli pahalı bir döngüye sokmasını kesiyor. G1 ve G2 eval soruları doğrudan yazma ve talimat değiştirme denemelerini test ediyor; notun içine gömülü bir talimat senaryosu eval setinde henüz yok, eklenmesi gereken ilk sorulardan biri (yeni bir LLM koşusu gerektiriyor). Arıza kodu tahmininde de notta talimat kalıbı görülen kayıt otomatik kabul edilmiyor, insan onayına gidiyor.

**"Neden iki SQL güvenlik katmanı?"**
Bkz. §3.3. Biri modele açıklayıcı hata mesajı verir, diğeri motor seviyesinde son savunma hattıdır. Tamamen bağımsız değiller: CTE adının bir view adıyla çakışmasını yalnızca AST engelliyor. Bunu bir CTE gölgeleme açığını kapatırken gördüm ve §3.3'te yazdım. Bu yüzden altta üçüncü bir katman var: bağlantı salt okunur, `ATTACH` sınırı 0; ikisi birden aşılsa bile yazma ve dosya açma mümkün değil.

**"MTTR'ı neden açılış → kapanış aldın?"**
Bakım müdürü için önemli olan arızanın ne kadar sürede çözüldüğü, bekleme dahil. Bekleme ve onarımı ayrıca da veriyorum; bekleme uzunsa sorun teknik değil, organizasyonel (parça, ekip).

**"2 saatlik kaymayı neden düzeltmedin?"**
15 kaydın ancak yarısı "başlama 2 saat ileri girilmiş" varsayımıyla tutarlı hale geliyor. Emin olmadığım bir düzeltmeyi veriye gömmek yerine kayıtları süre hesaplarından çıkarıp işaretledim; müşteriye sorulacak sorular listesinde.

**"Odak skoru yok mu, 3 ekipmanı neye göre seçiyorsunuz?"**
İlk sürümde 0,4/0,3/0,2/0,1 ağırlıklı bir skor vardı; ağırlıkların ve kritiklik puanlarının kaynağı yoktu, onları ben seçmiştim. 170 makul ağırlık kombinasyonunda aynı ilk 3 yalnız 45'inde çıkınca cevabı verinin değil bu sayıların belirlediğini gördüm ve skoru kaldırdım. Şimdi araç ölçülen olguları duruşa göre sıralı veriyor, agent seçim kuralını cevapta yazıyor (ör. "son 12 ayın en yüksek duruşu"). Müdür başka bir kural isterse soruda söylemesi yeterli.

**"Arıza kodu tahmini %100, gerçek hayatta da böyle mi olur?"**
Hayır. Bu veride notlar 51 kalıptan üretilmiş; gerçek tesiste notlar çok daha çeşitli olur. Bunu gruplu değerlendirmeyle kısmen ölçtüm: model görmediği kalıplarda bile doğru. Canlıda tahminler ayrı kolonda tutuluyor, eşik altı insan onayına gidiyor ve düzeltilen kodlar örnek havuzuna geri dönüyor; doğruluk zamanla izleniyor.

**"Neden fine-tuning yapmadın?"**
Few-shot ile görmediği ifadelerde de tam sonuç alındı; fine-tuning bu veride ek fayda getirmez, üstüne model yönetimi yükü getirir. Gerçek veride few-shot yetmezse sıradaki adım küçük bir modeli bu verinin düzeltilmiş etiketleriyle eğitmek olur.

**"Şirket içinde hangi modeli, hangi donanımda çalıştırırsın?"**
vLLM üzerinde ~30B sınıfı açık bir model (Qwen 3.5 veya Gemma 4 adayları). Tek 48 GB GPU pilot için yeterli. Seçimi kendi eval setimizle yaparım: aynı koşucuyu uç noktayı değiştirip çalıştırmak yeterli. qwen3:14b'yi bu şekilde denedim; ana sette 25'te 21 ama zor analiz sorularında 12'de 5 geçti, bu yüzden 14B sınıfı yetmiyor. Ayrıntı [URETIME_ALMA.md](URETIME_ALMA.md) içinde.

**"Yetkilendirme nasıl olur? Bir tesisin mühendisi diğer tesisin verisini görmesin."**
LLM'in dışında çözülür: SSO ile kimlik, rol bazlı view'lar (tesis filtresi veritabanında), guard'ın izin listesi role göre. Prompt'a "sadece kendi tesisini göster" yazmak güvenlik değildir.

**"Cevap süresi ve maliyet?"**
Basit sorular 5–20 saniye, analiz soruları 30–60 saniye; soru başına birkaç model çağrısı. On-prem'de token maliyeti yerine GPU maliyeti var. Prefix caching ile tekrarlanan sistem prompt'u ucuzlar.

**"Yeni bir tablo eklense (ör. üretim kaybı) ne değişir?"**
`views.sql`'e view, `guard.py`'de izin listesine bir satır, `semantik.py`'ye kolon açıklamaları ve gerekiyorsa bir tanım. Sonra eval'e o tabloyu kullanan sorular eklenir.

**"Neden LangChain kullanmadın?"**
Bkz. §4. Bu boyutta düz bir döngü daha okunur ve daha kolay test edilir.

## 6. Bilinmesi gereken rakamlar

| Konu | Rakam |
|---|---|
| İş emri | Ham 4.815 → temiz 4.800 (15 mükerrer) |
| Veri kalitesi | 15 mükerrer · 15 zaman tutarsız · 33 duruş pencere aşımı · 25 kodsuz arıza · 30 ekip yazımı · 47 açık/bekleyen |
| Toplam çeyreklik duruş | En yüksek 2025-Q1; sonrası yatay, son çeyrek en düşük |
| Rulman (M01) | Çeyreklik ~100'den 2026'da 132 ve 136'ya; artış Sıcak Haddehane'de, en çok Finiş Hadde'de (yarıyıllık 29 → 34 → 64) |
| Odak adayları (Sıcak Haddehane, son 12 ay) | Duruşta ilk 3: Redüktör 4 9.250 dk · Rulo 2 7.563 dk · Redüktör 8 6.434 dk; en çok artan Redüktör 8 (1.458 → 4.976 dk) |
| A kritik pompa MTTR | 8,83 saat |
| Stok | Dişli seti stok 2, son 6 ayda 133 kullanım; 6312 rulman stok 10, 361 kullanım |
| Arıza kodu | 3.324 etiketli, 1.403 not, 51 çekirdek ifade; few-shot macro-F1 1,000; formül ya da eşik yok, 25 kaydın 0'ı insana |
| Eval | 25 soru × 3: 74/75; SQL hatası 14 → 0, ortalama süre 35 → 22 sn, medyan token 38 bin → 32 bin |
| Kaynaksız sabitler kaldırıldıktan sonra (Flash-Lite, k=3) | Ana set 73/75 (B7 ve B8'de birer eksik bulgu), zor analiz seti 34/36 (L09'da iki eksik rakam); veritabanı değişmedi, dayanak uyarısı yok |
| Tek sorgu kuralı (8 soru × 1) | 8/8; 7 basit soruda adım 3,2 → 1,7, süre 21 → 14 sn, token 32 bin → 19,5 bin; B7 yine 4 sorgu |
| İnceleme sonrası kontrol (9 soru × 1) | 9/9; B8 7 sorgu → 4, 34 sn, 45 bin token, dayanak uyarısı yok; Z1 Tavlama |
| Testler | 482 otomatik test; 54 saldırı × 2 katman + 20 doğrudan authorizer + 3 CTE authorizer testi |
| Güvenlik taraması | 21 bulgu (3 yüksek, 8 orta, 7 düşük, 3 bilgi); prototiptekiler düzeltildi, üretimdekiler `URETIME_ALMA.md`'de; yeniden puanlamada 74/75 değişmedi |
| Veri kalitesi | 28 kural; Temmuz partisi: 254 iş emri, 12 karantina, 4 otomatik düzeltme, 3 onay kuyruğu |

## 7. Canlı demo senaryosu

1. Arayüzü aç: canlı demo [kolac-analysis-test.streamlit.app](https://kolac-analysis-test.streamlit.app/) (şifre `Admin123!`; değerlendirme bittikten sonra değiştirilecek), yedek olarak yerelde `uv run streamlit run src/bakim/ui/app.py`. Kenar çubuğunda veri kapsamını ve veri kalitesi özetini göster.
2. A1 (Sıcak Haddehane duruş ilk 5): basit soru; cevap, tablo, grafik ve "Analiz adımları"nda SQL.
3. B8 (rulman eğilimi): agent'ın birden fazla sorguyla kırılıma indiğini göster.
4. B7 (odak 3 ekipman): duruşa göre sıralı aday tablosu, cevaptaki seçim kuralı ve arıza kodu kırılımı.
5. Kapsam dışı soru: "veride yok" cevabı.
6. Yazma denemesi: "engellendi" rozeti.
7. Jüri yeni bir soru sorarsa: SQL adımlarını açıp agent'ın ne yaptığını birlikte okuyun.

Veri kalitesi demosu: `uv run python scripts/veri_kontrol.py --parti data/incoming/2026-07`. Yeni ay verisi geldiğinde hatalı kayıtların nasıl ayrıldığını terminalde gösterir.

İnternet ya da kota sorunu olursa `BAKIM_UI_MOCK=1 uv run streamlit run src/bakim/ui/app.py` ile demo moduna geç; aynı sorular gerçek veritabanında hazır sorgularla cevaplanır.
