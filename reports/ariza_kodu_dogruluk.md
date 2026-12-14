# Eksik arıza kodlarının tahmini ve doğruluğu

## Kısa cevap

Arıza kodu boş 25 iş emrinin hepsine kod atandı: `outputs/ariza_kodu_tahminleri.csv`. Kullanılan yöntem, benzer geçmiş notları örnek olarak veren LLM sınıflandırması (few-shot, model `gemini-3.8-flash`, her not için 3 örnekleme). LLM gerçekten koşuldu; değerlendirme ve 25 kaydın tahmini dahil yaklaşık 520 başarılı çağrı yapıldı.

25 tahminin hepsi üç kontrolden geçiyor: LLM'in üç cevabı aynı, TF-IDF modeli aynı kodu veriyor ve kod, iş emrini kapatan ekibin alanıyla uyumlu. Güven skorları 0,997 ile 0,9995 arasında. Önerdiğim insan onayı eşiği 0,6; bu 25 kayıttan hiçbiri eşiğin altında kalmıyor.

Bunu "model %100 doğru" diye okumamak gerekiyor. Aşağıda anlattığım gibi bu veri seti alışılmadık derecede düzenli. Asıl değer, sahadaki dağınık notlar için kurulan ölçüm düzeninde ve eşik mekanizmasında.

## Veriye ilk bakış

Etiketli 3.324 arıza iş emrinde 1.403 farklı not metni var. Ama bu notların çoğu aynı cümlenin farklı paketlenmiş hali:

- Başta kalıp ifadeler: "Acil çağrı -", "Gece vardiyası:", "Operatör bildirdi:", "Vardiya devrinde fark edildi,"
- Sonda kalıp ifadeler: "Takip edilecek.", "2 kişi çalıştı.", "Ustabaşı bilgilendirildi.", "Hat yeniden devreye alındı.", "- parça bekleniyor"
- Bazı notlar tamamen büyük harfle yazılmış. Büyütme Türkçe bilmeyen bir sistemle yapılmış ("BILGILENDIRILDI", "ÇALIŞTI"), yani büyük I'nın aslının ı mı i mi olduğu geri kazanılamıyor.
- Kısaltma ("rlmn") ve yazım hatası ("titreşm") var.

Bunlar temizlenince geriye **51 çekirdek ifade** kalıyor ve her ifade etiketli veride hep aynı koda bağlı. Hiçbir ifade iki farklı kodla girilmemiş. Sınıflar dengesiz: M01 674 kayıt, O02 yalnızca 28 kayıt (4 ifade).

Kodu boş 25 kaydın çekirdek ifadelerinin hepsi etiketli veride birebir geçiyor. Yani bu 25 kayıt aslında "zor" değil; zorluk, ileride hiç görülmemiş bir yazımla gelecek notlarda.

## Normalizasyon

`src/bakim/ariza_kodu/normalize.py`:

1. Küçük harfe çevirirken I, İ, ı ve i tek harfe (i) katlanıyor. Doğru Türkçe küçültme (I → ı) burada yanlış sonuç veriyor, çünkü büyük harfli notlar zaten Türkçe kurala göre büyütülmemiş. Katlama karakter karakter yapılıyor ve metnin uzunluğunu değiştirmiyor; böylece katlanmış metinde bulunan kalıp sınırları orijinal metne de uygulanabiliyor.
2. Baştaki ve sondaki kalıp ifadeler, art arda gelseler de, siliniyor.
3. Kısaltmalar açılıyor (şimdilik yalnızca rlmn → rulman; sözlüğe eklemek tek satır).

İki çıktı var: `normalize_not` karşılaştırma ve gruplama anahtarı (katlanmış, küçük harf), `temiz_not` ise LLM'e gösterilen metin (kalıplar atılmış, harfler olduğu gibi).

## Değerlendirme düzeni ve neden böyle

**Neden rastgele bölme değil.** Aynı çekirdek ifade hem eğitimde hem testte olursa model notu anlamıyor, ezberliyor. Bunu ölçtüm: rastgele 5 kat bölmede TF-IDF modeli **%100** doğruluk veriyor. Bu sayı, yeni bir yazımla gelen not için hiçbir şey söylemiyor.

**Yapılan.** Katlar normalize edilmiş not metnine (çekirdek ifadeye) göre gruplandı, sınıf dağılımı korunarak (`StratifiedGroupKFold`, 5 kat). Bir ifade hangi kattaysa onun bütün yazım varyantları da orada. Yani her yöntem, test ettiği ifadeyi eğitimde hiç görmemiş oluyor. Bu, sahadaki en kötü duruma yakın bir ölçüm: teknisyen alışılmış ifadeyi değil, yeni bir cümle yazmış.

51 grup az olduğu için katların sınıf dağılımı birebir tutmuyor (örneğin O02'nin 4 ifadesi 4 ayrı katta). Bu yüzden tek bir test bölmesi yerine 5 katın hepsini kullanıp her satır için "kendi grubunu görmemiş" bir tahmin üretiyorum.

**LLM test kümesi.** LLM'i 3.324 satırın hepsinde koşmak gereksiz pahalı ve bir şey katmıyor, çünkü satırların çoğu aynı ifadenin tekrarı. Bunun yerine her çekirdek ifadeden 4 satır alındı: 51 × 4 = **204 satır**. Böylece:

- her ifade ve her sınıf, 4 ifadesiyle O02 dahil, test ediliyor;
- maliyet satır sayısıyla değil ifade sayısıyla büyüyor.

Dürüst olmak gerekirse bu 204 satır 66 farklı metne karşılık geliyor (aynı ifadenin küçük ve büyük harfli yazımları gibi). Önbellek aynı istemi tekrar sormadığı için LLM açısından bağımsız test birimi 66 metin, 51 ifade. Sonuçları bu ölçekte okumak lazım.

Few-shot örnekleri her satır için yalnızca o satırın **eğitim katlarından** seçiliyor. Test edilen ifade örnekler arasında hiç yer almıyor; bunu bir test de kontrol ediyor.

Bütün yöntemler aynı 204 satır üzerinde karşılaştırıldı. LLM'siz yöntemler ayrıca 3.324 satırın tamamında da ölçüldü.

## Karşılaştırılan yöntemler

| Yöntem | Ne yapıyor |
|---|---|
| Çoğunluk sınıfı | Her nota eğitimdeki en sık kodu veriyor. Alt sınır. |
| TF-IDF + LR | Karakter 2–5-gram TF-IDF, sınıf ağırlıkları dengelenmiş lojistik regresyon. Karakter n-gram yazım hatasına ve kısaltmaya dayanıklı. |
| TF-IDF + LR + ekip kısıtı | Aynı model; iş emrini kapatan ekibin geçmişte hiç girmediği kodların olasılığı sıfırlanıyor. Veride Mekanik Bakım yalnızca M ve H, Elektrik Bakım yalnızca E, Otomasyon yalnızca O kodları girmiş. Ekip bilgisi tahmin anında mevcut, bu yüzden sızıntı değil. |
| LLM zero-shot | Kod listesi ve açıklamaları, kısa kurallar, kısaltma sözlüğü. Not başına 3 örnekleme. |
| LLM few-shot | Aynısı, ek olarak TF-IDF benzerliğiyle bulunan en yakın 8 etiketli ifade kodlarıyla birlikte veriliyor. |

LLM çıktısı JSON şemasıyla kod listesine kısıtlı (`response_format: json_schema`, `enum`). Sağlayıcı şemayı reddederse JSON moduna, o da olmazsa serbest metne düşülüyor; her durumda gelen kod listeye karşı yeniden doğrulanıyor. Bu koşuda şema modu sorunsuz çalıştı ve 1.224 oyun hiçbiri geçersiz değildi.

## Sonuçlar

Gruplu 5 kat çapraz doğrulama:

| Yöntem | 204 satır accuracy | 204 satır macro-F1 | 3.324 satır accuracy | 3.324 satır macro-F1 |
|---|---|---|---|---|
| Çoğunluk sınıfı | 0,118 | 0,018 | 0,203 | 0,028 |
| TF-IDF + LR | 0,804 | 0,802 | 0,819 | 0,775 |
| TF-IDF + LR + ekip | 0,902 | 0,895 | 0,904 | 0,888 |
| LLM zero-shot | 0,961 | 0,956 | – | – |
| **LLM few-shot** | **1,000** | **1,000** | – | – |

Karşılaştırma için: rastgele bölmede TF-IDF 1,000. Aradaki fark sızıntının boyutu.

Seçim 204 satırlık ortak küme üzerinde macro-F1'e göre yapıldı. Macro-F1'i öne aldım çünkü O02 gibi seyrek kodlarda yapılan hata accuracy'de neredeyse görünmüyor.

### Confusion matrix

LLM few-shot'ın 204 satırda hatası yok, matrisi tamamen köşegen. Bilgi veren matris LLM'siz en iyi yöntemin, tüm etiketli veri üzerinde (TF-IDF + ekip kısıtı):

| gerçek \ tahmin | E01 | E02 | E03 | H01 | H02 | M01 | M02 | M03 | M04 | M05 | O01 | O02 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E01 | 336 | | | | | | | | | | | |
| E02 | | 227 | | | | | | | | | | |
| E03 | | | 221 | | | | | | | | | |
| H01 | | | | 121 | 53 | | | | 61 | | | |
| H02 | | | | | 101 | | | | | | | |
| M01 | | | | | | 674 | | | | | | |
| M02 | | | | | | 36 | 72 | | | | | |
| M03 | | | | | | | | 540 | | | | |
| M04 | | | | 169 | | | | | 200 | | | |
| M05 | | | | | | | | | | 221 | | |
| O01 | | | | | | | | | | | 264 | |
| O02 | | | | | | | | | | | | 28 |

Tam tablolar, sınıf bazında precision/recall ve eşik tabloları `outputs/ariza_kodu_sonuclar.md` dosyasında. Satır bazında tahminler `outputs/ariza_kodu_eval_tahminleri.csv` (LLM kümesi) ve `outputs/ariza_kodu_oof_tahminleri.csv` (tüm etiketli veri) dosyalarında.

## Hata analizi

**TF-IDF'in hataları 5 ifadede toplanıyor** ve hepsi "kelime benziyor, anlam farklı" türünden:

| Not (çekirdek) | Doğru | TF-IDF | Adet |
|---|---|---|---|
| keçe kaçağı, keçe seti değişti | M04 | H01 | 92 |
| mil çıkışından yağ sızıntısı | M04 | H01 | 77 |
| silindir rakorundan yağ kaçağı | H01 | M04 | 61 |
| hidrolik kaçak, rakor sıkıldı | H01 | H02 | 53 |
| kama yuvası açılmış, yeni kama işlendi | M02 | M01 | 36 |

"Kaçak" ve "yağ" kelimeleri hem keçe/sızdırmazlık (M04) hem hidrolik kaçak (H01) notlarında geçiyor. Bu ifadelerden biri eğitimde yokken model hangi tarafa ait olduğunu harf dizilerinden çıkaramıyor. Ekip kısıtı burada yardım etmiyor, çünkü M04 ve H01'i aynı ekip (Mekanik Bakım) giriyor. Ekip kısıtının kazandırdığı yaklaşık 9 puan, tamamen ekipler arası karışıklıkların ortadan kalkmasından geliyor.

**LLM zero-shot'ın 8 hatası tek bir yerde:** H02 (basınç düşümü) olması gereken iki ifadeyi M04 (sızdırmazlık/keçe) olarak kodluyor:

- "basınç tutmuyor conta değişti"
- "hidrolik basınç 80 bara düşüyor, pompa contası yenilendi"

Model "conta değişti" kısmını parça olarak alıp sızdırmazlığa gidiyor. Prompt'taki "değiştirilen parçayı esas al" kuralının yan etkisi. Bu tesiste ise belirti (basınç kaybı) esas alınıyor. Few-shot bu belirsizliği çözüyor, çünkü benzer geçmiş notlarda "basınç" geçen ifadelerin H02 girildiğini görüyor. Bu, tesisin kodlama alışkanlığının prompt'a yazılan kurallardan daha güvenilir bir kaynak olduğunu gösteriyor.

**Few-shot'ın hatası yok**, ama bu sonucu iki şeyle birlikte okumak gerekiyor: test 51 ifadeden ibaret ve notlar şablon düzeninde. Sahadaki gerçek notlarda birden fazla arıza, belirsiz ifade ya da yanlış girilmiş etiket olacak. Ayrıca bu sonuç tek bir model sürümüyle alındı; model değişirse ölçüm tekrarlanmalı.

## Güven skoru ve insan onayı eşiği

Modele "ne kadar eminsin" diye sorulmadı; sözel güven skorları iyimser ve 90–100 bandında toplanıyor. Skor üç sinyalden türetiliyor (`metrikler.guven_skoru`):

- **Örnekleme oyu:** aynı not 3 kez sınıflandırılıyor (temperature 0,7); seçilen kodun aldığı oy oranı.
- **LLM–TF-IDF uyuşması:** TF-IDF modelinin (ekip kısıtlı) LLM'in seçtiği koda verdiği olasılık. İki model ayrışırsa bu sayı düşük kalıyor.
- **Ekip uyumu:** kod, iş emrini kapatan ekibin hiç girmediği bir kodsa skor yarıya iniyor.

`güven = (oy oranı + TF-IDF olasılığı) / 2`, ekip uyumsuzsa × 0,5. LLM yoksa yalnızca TF-IDF olasılığı kullanılıyor.

Logprob kullanmadım; OpenAI-uyumlu Gemini uç noktasında desteği sağlayıcıya ve modele göre değişiyor, oy + uyuşma yaklaşımı her sağlayıcıda (on-prem vLLM dahil) aynı çalışıyor.

**Skor işe yarıyor mu?** Zero-shot bunu iyi gösteriyor, çünkü hatası olan yöntem o:

| Eşik | Otomatik kabul (kapsam) | Otomatik kabul doğruluğu | Kaçan hata | İnsana giden |
|---|---|---|---|---|
| 0 | %100 | 0,961 | 8 | 0 |
| 0,5 | %100 | 0,961 | 8 | 0 |
| **0,6** | **%92** | **1,000** | **0** | **16** |
| 0,7 | %86 | 1,000 | 0 | 28 |
| 0,9 | %65 | 1,000 | 0 | 72 |

Zero-shot'ın 8 hatasının hepsi 0,51 civarında skor alıyor: LLM üç oyda da emin ama TF-IDF aynı koda neredeyse hiç olasılık vermiyor. 0,6 eşiği bunların hepsini insana gönderiyor.

Few-shot'ta (seçilen yöntem) eşik 0,6'da kapsam %96. İnsana giden 8 satır "keçe kaçağı" ve "mil çıkışından yağ sızıntısı" notları; few-shot bunları doğru biliyor, TF-IDF ise H01 diyor. Yani 0,5–0,6 bandı tam olarak iki sinyalin ayrıştığı bant. Zero-shot'ta bu bandın tamamı hata, few-shot'ta tamamı doğru. Sahada hangisinin geçerli olduğunu bilemeyiz.

**Önerilen eşik: 0,6.** Seçim kuralı (`metrikler.esik_sec`): otomatik kabul edilenlerde doğruluğu en az %98 tutan en düşük eşik, ama 0,6'dan aşağı inmeden. Bu taban, LLM'in TF-IDF'le açıkça ayrıştığı durumların, test setinde hata görülmese bile otomatik kabul edilmemesi için. 66 metinlik bir testte sıfır hata, hata oranının sıfır olduğunu göstermez; "üçler kuralı" ile kabaca %5'e kadar bir hata payını dışlayamıyoruz. Hedef doğruluk (%98) bir iş kararı; `--hedef-dogruluk` ile değiştirilebilir.

LLM erişilemezse yedek yöntem TF-IDF + ekip kısıtı. Onun eşiği de tüm etiketli veride aynı kuralla 0,6 çıkıyor: kapsam %80, otomatik kabul doğruluğu 1,000. Yani LLM olmadan da kayıtların beşte dördü güvenle otomatik kodlanabiliyor.

## 25 kaydın tahmini

| İş emri | Ekip | Not (temizlenmiş) | Kod | Güven |
|---|---|---|---|---|
| IE-000054 | Mekanik | RULMAN KAFESI KIRIK | M01 | 0,9975 |
| IE-000067 | Elektrik | kablo ezilmiş yenilendi | E03 | 0,9995 |
| IE-000132 | Mekanik | TITREŞIM VAR AMA KAYNAĞI BULUNAMADI, IZLEMEYE ALINDI | M03 | 0,9973 |
| IE-000579 | Elektrik | sürücü fanı arızalı, aşırı ısınma | E02 | 0,9994 |
| IE-000748 | Elektrik | sargı kısa devre, motor değiştirildi | E01 | 0,9993 |
| IE-000919 | Elektrik | sargı kısa devre, motor değiştirildi | E01 | 0,9993 |
| IE-001270 | Elektrik | kablo ezilmiş yenilendi | E03 | 0,9995 |
| IE-001420 | Mekanik | hortum çatlamış, değişti yağ eklendi | H01 | 0,9973 |
| IE-002214 | Mekanik | kaplin boşluğu fazla, elastik eleman değişti | M02 | 0,998 |
| IE-002285 | Mekanik | dişli kırık diş tespit edildi | M05 | 0,998 |
| IE-002450 | Elektrik | drive overcurrent hatası | E02 | 0,9994 |
| IE-002523 | Mekanik | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0,9977 |
| IE-002742 | Mekanik | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0,9977 |
| IE-002826 | Mekanik | titreşim yüksek, balans yapıldı | M03 | 0,9987 |
| IE-003716 | Mekanik | gövdede aşırı titreşim, hizalama yapıldı | M03 | 0,9977 |
| IE-003749 | Mekanik | rlmn dağılmış, yenisi takıldı | M01 | 0,9977 |
| IE-003838 | Elektrik | motor sargısı yanmış | E01 | 0,9995 |
| IE-003870 | Mekanik | hidrolik kaçak, rakor sıkıldı | H01 | 0,9972 |
| IE-003968 | Mekanik | rulman kafesi kırık | M01 | 0,9975 |
| IE-004084 | Mekanik | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0,9977 |
| IE-004341 | Elektrik | inverter F0001 hatası, reset sonrası tekrar etti, kart değişti | E02 | 0,9995 |
| IE-004425 | Mekanik | gövdede aşırı titreşim, hizalama yapıldı | M03 | 0,9977 |
| IE-004681 | Elektrik | sürücü fanı arızalı, aşırı ısınma | E02 | 0,9994 |
| IE-004712 | Elektrik | bağlantı kutusunda oksitlenme, temizlendi | E03 | 0,9993 |
| IE-004713 | Elektrik | kablo ezilmiş yenilendi | E03 | 0,9995 |

Dağılım: M01 6, E02 4, E03 4, M03 4, E01 3, H01 2, M02 1, M05 1.

Tutarlılık kontrolleri (`outputs/ariza_kodu_tahmin_detay.csv`):

- 25/25 kayıtta LLM few-shot, LLM zero-shot ve TF-IDF aynı kodu veriyor; few-shot'ın üç oyu da aynı.
- 25/25 kayıtta kod, aynı çekirdek ifadenin etiketli veride girildiği kodla birebir aynı.
- 25/25 kayıtta kod ekip alanıyla uyumlu (Elektrik Bakım → E, Mekanik Bakım → M/H).
- Hiçbiri eşiğin altında değil; insan onayına giden kayıt yok.

CSV'nin `yontem` kolonu `llm_few_shot`. LLM bir kayıtta cevap veremezse o satır otomatik olarak TF-IDF + ekip kısıtına düşer ve `tfidf_lr_ekip|llm_few_shot_cevap_vermedi` diye etiketlenir. LLM hiç koşulmazsa etiket `tfidf_lr_ekip|llm_kosulmadi` olur. Bu iki yol da denendi.

## Canlıda kullanım önerisi

1. **Ham kodun üzerine yazılmaz.** Tahmin ayrı kolonda durur, yanında kaynak etiketi ve güven skoru olur. Veri katmanı bunu zaten böyle yapıyor: `v_is_emirleri` içinde `ariza_kodu` dokunulmadan kalıyor, `ariza_kodu_tamamlanmis` ise kod boşsa tahmini alıyor ve `ariza_kodu_kaynagi = 'tahmin'`, `ariza_kodu_guven_skoru` ile işaretleniyor. Analizlerde tahmini kodların payı her zaman görünür olmalı.
2. **En iyi an, iş emri kapanırken.** Teknisyen notu yazıp kodu boş bıraktığında sistem bir kod önerir. Skor 0,6 ve üstündeyse öneri ön seçili gelir, teknisyen ya da ustabaşı tek tıkla onaylar. Altındaysa öneri gösterilir ama onay zorunlu tutulur; ekip uyumsuzluğu varsa kayıt her zaman insana gider.
3. **Geriye dönük toplu doldurma** (bu 25 kayıt gibi): eşik üstü otomatik doldurulur, eşik altı haftalık bir onay listesine düşer.
4. **Düzeltmeler örnek havuzuna döner.** İnsanın onayladığı ya da düzelttiği her kod etiketli veriye eklenir. Few-shot örnekleri ve TF-IDF modeli bu havuzdan beslendiği için yeni bir ifade bir kez düzeltildikten sonra tekrar sorun olmaz. TF-IDF birkaç saniyede yeniden eğitilir, LLM tarafında eğitim gerekmez.
5. **Drift izleme**, aylık:
   - insana giden kayıt oranı (artıyorsa yeni tip notlar geliyor demektir);
   - insanın öneriyi düzeltme oranı ve en çok düzeltilen kod çiftleri;
   - yeni gelen notların ne kadarının bilinen bir çekirdek ifadeyle eşleşmediği;
   - kod dağılımının geçmişe göre kayması;
   - model ya da prompt değiştiğinde bu değerlendirmenin tekrar koşulması (regresyon kapısı).
6. **Maliyet ve on-prem.** Bir not, örnekleriyle birlikte yaklaşık 500 girdi tokeni ve 3 kısa çağrı. Bu değerlendirmenin tamamı ~520 çağrı, ~244 bin girdi tokeni ve ~6 bin çıktı tokeni tuttu. Kod, OpenAI-uyumlu her uç noktayla (vLLM, Ollama) değişmeden çalışıyor. LLM tamamen kapatılırsa TF-IDF + ekip kısıtı %90 doğrulukla yedek görevi görüyor.

## LLM koşusu hakkında not

LLM yöntemleri gerçekten koşuldu (`gemini-3.8-flash`, Gemini'nin OpenAI-uyumlu uç noktası). İlk koşunun ortasında Gemini projesi aylık harcama sınırına takıldı (HTTP 429, `RESOURCE_EXHAUSTED`); few-shot çağrılarının bir kısmı ve 25 kaydın LLM tahminleri o koşuda alınamadı. Kodu buna göre sağlamlaştırdım: hız sınırında bekleyip yeniden deneme, art arda 8 hatadan sonra yeni çağrıyı kesen bir devre kesici, ve LLM cevap vermezse TF-IDF yedeği. Sınır kalkınca script yeniden çalıştırıldı, önbellek sayesinde yalnızca eksik ~120 çağrı yapıldı ve bütün sayılar tam veriyle üretildi. Bu rapordaki hiçbir sonuç eksik LLM cevabına dayanmıyor (cevap oranı iki yöntemde de %100, geçersiz oy 0).

## Nasıl yeniden üretilir

```bash
uv run python scripts/predict_codes.py            # .env'de LLM_API_KEY ve LLM_MODEL varsa LLM yöntemleri de koşar
uv run python scripts/predict_codes.py --llm-yok  # anahtarsız, yalnızca LLM'siz yöntemler
uv run pytest tests/test_ariza_kodu*.py
```

LLM cevapları `outputs/ariza_kodu_llm_onbellek.json` dosyasında saklanıyor. Tekrar koşu API'ye gitmiyor ve 10–30 saniye sürüyor; önbellek silinirse farklı istemlerin hepsi (yaklaşık 460 çağrı) yeniden sorulur. Script her koşuda şunları üretiyor:

| Dosya | İçerik |
|---|---|
| `outputs/ariza_kodu_tahminleri.csv` | 25 kaydın nihai tahmini (`scripts/build_db.py` bunu okuyor) |
| `outputs/ariza_kodu_tahmin_detay.csv` | 25 kayıt için tüm yöntemlerin cevabı, oylar, kontroller |
| `outputs/ariza_kodu_sonuclar.md` | Bu rapordaki tabloların otomatik üretilen hali |
| `outputs/ariza_kodu_degerlendirme.json` | Metrikler, ayarlar, LLM çağrı istatistikleri |
| `outputs/ariza_kodu_eval_tahminleri.csv`, `outputs/ariza_kodu_oof_tahminleri.csv` | Satır bazında değerlendirme tahminleri |

Kod `src/bakim/ariza_kodu/` altında: `normalize.py` (metin), `veri.py` (okuma), `bolme.py` (gruplu bölme, LLM alt kümesi), `klasik.py` (çoğunluk, TF-IDF, ekip kısıtı, few-shot örnek havuzu), `llm_siniflandirici.py` (prompt, şema, oylama, önbellek), `metrikler.py` (metrikler, güven skoru, eşik), `pipeline.py` (beş adımlık değerlendirme ve nihai tahmin), `rapor.py` (CSV, JSON ve markdown çıktıları).

## Teknik notlar

- Kurulu scikit-learn 1.10 sürümünde `LogisticRegression(C=...)` kullanımdan kalkmış durumda; kodda `alpha` (= 1/C) kullanıldı.
- Tahminler `scripts/build_db.py` koşusunda `ariza_kodu_tahmin` tablosuna yüklenir.
