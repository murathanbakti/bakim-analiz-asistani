# Arıza kodu tahmini: sayısal sonuçlar

Bu dosya `uv run python scripts/predict_codes.py` ile üretilir.

- Etiketli arıza: 3324, farklı çekirdek ifade: 51
- LLM alt kümesi: 204 satır, 51 çekirdek ifade; tüm yöntemlerin cevap verdiği karşılaştırma kümesi: 204 satır
- LLM koşuldu: evet (model `gemini-3.8-flash`, 3 oy, çıktı modu `json_schema`, 441 yeni çağrı, 783 önbellekten, 0 hata {}, cevap oranı {'llm_zero_shot': 1.0, 'llm_few_shot': 1.0}, cevapsız kalan satırların sınıfları {})
- Sızıntılı referans (rastgele bölme, TF-IDF) accuracy: 1.0
- Seçilen yöntem: `llm_few_shot`, yedek yöntem: `tfidf_lr_ekip`
- Karar: kodu model kendisi seçer ve gerekçesini yazar; formül ya da eşik yok. Yalnızca kod işi kapatan ekibin hiç girmediği bir kodsa, bilinen bir ifadeyle çelişiyorsa, notta talimat şüphesi varsa ya da LLM cevap vermediyse kayıt insan onayına gider

## Yöntem karşılaştırması (gruplu 5 kat çapraz doğrulama)

| yontem | karsilastirma_accuracy | karsilastirma_macro_f1 | tum_veri_accuracy | tum_veri_macro_f1 |
|---|---|---|---|---|
| cogunluk | 0.1176 | 0.0175 | 0.2028 | 0.0281 |
| tfidf_lr | 0.8039 | 0.8015 | 0.8186 | 0.7754 |
| tfidf_lr_ekip | 0.902 | 0.895 | 0.904 | 0.8885 |
| llm_zero_shot | 0.9608 | 0.9556 |  |  |
| llm_few_shot | 1.0 | 1.0 |  |  |

## Confusion matrix: `llm_few_shot` (karşılaştırma kümesi)

| gercek | E01 | E02 | E03 | H01 | H02 | M01 | M02 | M03 | M04 | M05 | O01 | O02 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E01 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| E02 | 0 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| E03 | 0 | 0 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| H01 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| H02 | 0 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| M01 | 0 | 0 | 0 | 0 | 0 | 24 | 0 | 0 | 0 | 0 | 0 | 0 |
| M02 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 0 | 0 |
| M03 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |
| M04 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 0 | 0 | 0 |
| M05 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 0 | 0 |
| O01 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 | 0 |
| O02 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 |

## Sınıf bazında

| kod | n | dogru | recall | precision | en_sik_karistigi |
|---|---|---|---|---|---|
| E01 | 16 | 16 | 1.0 | 1.0 |  |
| E02 | 16 | 16 | 1.0 | 1.0 |  |
| E03 | 16 | 16 | 1.0 | 1.0 |  |
| H01 | 16 | 16 | 1.0 | 1.0 |  |
| H02 | 16 | 16 | 1.0 | 1.0 |  |
| M01 | 24 | 24 | 1.0 | 1.0 |  |
| M02 | 16 | 16 | 1.0 | 1.0 |  |
| M03 | 20 | 20 | 1.0 | 1.0 |  |
| M04 | 16 | 16 | 1.0 | 1.0 |  |
| M05 | 16 | 16 | 1.0 | 1.0 |  |
| O01 | 16 | 16 | 1.0 | 1.0 |  |
| O02 | 16 | 16 | 1.0 | 1.0 |  |

## En sık yanlış tahminler (çekirdek ifade bazında)

| cekirdek | gercek | tahmin | adet |
|---|---|---|---|

## Confusion matrix: `tfidf_lr_ekip` (tüm etiketli veri, LLM'siz en iyi yöntem)

| gercek | E01 | E02 | E03 | H01 | H02 | M01 | M02 | M03 | M04 | M05 | O01 | O02 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E01 | 336 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| E02 | 0 | 227 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| E03 | 0 | 0 | 221 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| H01 | 0 | 0 | 0 | 121 | 53 | 0 | 0 | 0 | 61 | 0 | 0 | 0 |
| H02 | 0 | 0 | 0 | 0 | 101 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| M01 | 0 | 0 | 0 | 0 | 0 | 674 | 0 | 0 | 0 | 0 | 0 | 0 |
| M02 | 0 | 0 | 0 | 0 | 0 | 36 | 72 | 0 | 0 | 0 | 0 | 0 |
| M03 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 540 | 0 | 0 | 0 | 0 |
| M04 | 0 | 0 | 0 | 169 | 0 | 0 | 0 | 0 | 200 | 0 | 0 | 0 |
| M05 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 221 | 0 | 0 |
| O01 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 264 | 0 |
| O02 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 28 |

| kod | n | dogru | recall | precision | en_sik_karistigi |
|---|---|---|---|---|---|
| E01 | 336 | 336 | 1.0 | 1.0 |  |
| E02 | 227 | 227 | 1.0 | 1.0 |  |
| E03 | 221 | 221 | 1.0 | 1.0 |  |
| H01 | 235 | 121 | 0.515 | 0.417 | M04 (61) |
| H02 | 101 | 101 | 1.0 | 0.656 |  |
| M01 | 674 | 674 | 1.0 | 0.949 |  |
| M02 | 108 | 72 | 0.667 | 1.0 | M01 (36) |
| M03 | 540 | 540 | 1.0 | 1.0 |  |
| M04 | 369 | 200 | 0.542 | 0.766 | H01 (169) |
| M05 | 221 | 221 | 1.0 | 1.0 |  |
| O01 | 264 | 264 | 1.0 | 1.0 |  |
| O02 | 28 | 28 | 1.0 | 1.0 |  |

### `tfidf_lr_ekip` en sık yanlışları

| cekirdek | gercek | tahmin | adet |
|---|---|---|---|
| keçe kaçaği, keçe seti değişti | M04 | H01 | 92 |
| mil çikişindan yağ sizintisi | M04 | H01 | 77 |
| silindir rakorundan yağ kaçaği | H01 | M04 | 61 |
| hidrolik kaçak, rakor sikildi | H01 | H02 | 53 |
| kama yuvasi açilmiş, yeni kama işlendi | M02 | M01 | 36 |

### `llm_zero_shot` yanlışları (karşılaştırma kümesi)

| temiz | gercek | tahmin | adet |
|---|---|---|---|
| HIDROLIK BASINÇ 80 BARA DÜŞÜYOR, POMPA CONTASI YENILENDI | H02 | M04 | 1 |
| basınç tutmuyor conta değişti | H02 | M04 | 4 |
| hidrolik basınç 80 bara düşüyor, pompa contası yenilendi | H02 | M04 | 3 |

## Kodu boş 25 kayıt için tahminler

| is_emri_id | ekip | temiz | tahmin_edilen_kod | guven_skoru | yontem | bilinen_ifade_kodu | ekip_uyumlu | insan_onayi | model_gerekcesi |
|---|---|---|---|---|---|---|---|---|---|
| IE-000054 | Mekanik Bakım | RULMAN KAFESI KIRIK | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta doğrudan rulman kafesinin kırık olduğu belirtildiği için mekanik rulman hasarı seçilmiştir. |
| IE-000067 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 1.0 | llm_few_shot | E03 | True | False | Ezilen kablonun yenilendiği açıkça belirtildiği için kablo/bağlantı hatası seçilmiştir. |
| IE-000132 | Mekanik Bakım | TITREŞIM VAR AMA KAYNAĞI BULUNAMADI, IZLEMEYE ALINDI | M03 | 1.0 | llm_few_shot | M03 | True | False | Herhangi bir arızalı parça tespit edilemediğinden ana belirti olan titreşim dikkate alınarak M03 kodu seçilmiştir. |
| IE-000579 | Elektrik Bakım | sürücü fanı arızalı, aşırı ısınma | E02 | 1.0 | llm_few_shot | E02 | True | False | Notta doğrudan sürücü fanı arızası ve buna bağlı aşırı ısınma belirtildiği için sürücü arızası kodu seçilmiştir. |
| IE-000748 | Elektrik Bakım | sargı kısa devre, motor değiştirildi | E01 | 1.0 | llm_few_shot | E01 | True | False | Notta geçen 'sargı kısa devre' ifadesi doğrudan motor sargı arızasını belirtmektedir. |
| IE-000919 | Elektrik Bakım | sargı kısa devre, motor değiştirildi | E01 | 1.0 | llm_few_shot | E01 | True | False | Notta doğrudan motor sargısında kısa devre olduğu ve motorun değiştirildiği belirtilmiştir. |
| IE-001270 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 1.0 | llm_few_shot | E03 | True | False | Ezilen kablonun yenilendiği açıkça belirtildiği için kablo/bağlantı hatası seçilmiştir. |
| IE-001420 | Mekanik Bakım | hortum çatlamış, değişti yağ eklendi | H01 | 1.0 | llm_few_shot | H01 | True | False | Hortum çatlaması ve yağ eklenmesi hidrolik kaçak olduğunu göstermektedir. |
| IE-002214 | Mekanik Bakım | kaplin boşluğu fazla, elastik eleman değişti | M02 | 1.0 | llm_few_shot | M02 | True | False | Notta kaplin boşluğu tespit edilerek kapline ait elastik elemanın değiştirildiği belirtilmiştir. |
| IE-002285 | Mekanik Bakım | dişli kırık diş tespit edildi | M05 | 1.0 | llm_few_shot | M05 | True | False | Notta dişlide kırık diş tespit edildiği doğrudan belirtildiği için dişli hasarı/aşınması kodu seçilmiştir. |
| IE-002450 | Elektrik Bakım | drive overcurrent hatası | E02 | 1.0 | llm_few_shot | E02 | True | False | Notta doğrudan sürücü (drive) kaynaklı aşırı akım (overcurrent) hatası belirtildiği için sürücü arızası olarak değerlendirildi. |
| IE-002523 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta sökülen rulmanın bitmiş olduğu doğrudan belirtilmiştir. |
| IE-002742 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta sökülen rulmanın bitmiş olduğu doğrudan belirtilmiştir. |
| IE-002826 | Mekanik Bakım | titreşim yüksek, balans yapıldı | M03 | 1.0 | llm_few_shot | M03 | True | False | Notta aşırı titreşim belirtisi ve buna yönelik balans ayarı yapıldığı ifade edilmektedir. |
| IE-003716 | Mekanik Bakım | gövdede aşırı titreşim, hizalama yapıldı | M03 | 1.0 | llm_few_shot | M03 | True | False | Notta doğrudan aşırı titreşim belirtisi ve hizalama işlemi belirtildiği için M03 seçilmiştir. |
| IE-003749 | Mekanik Bakım | rlmn dağılmış, yenisi takıldı | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta geçen 'rlmn' kısaltmasının dağılması ve yenilenmesi rulman hasarını gösterir. |
| IE-003838 | Elektrik Bakım | motor sargısı yanmış | E01 | 1.0 | llm_few_shot | E01 | True | False | Notta doğrudan motor sargısının yandığı belirtilmektedir. |
| IE-003870 | Mekanik Bakım | hidrolik kaçak, rakor sıkıldı | H01 | 1.0 | llm_few_shot | H01 | True | False | Notta doğrudan hidrolik kaçak belirtilmiş ve rakor sıkılarak müdahale edilmiştir. |
| IE-003968 | Mekanik Bakım | rulman kafesi kırık | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta doğrudan rulman kafesinin kırık olduğu belirtilerek rulman hasarı bildirilmiştir. |
| IE-004084 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 1.0 | llm_few_shot | M01 | True | False | Notta sökülen rulmanın bitmiş olduğu doğrudan belirtilmiştir. |
| IE-004341 | Elektrik Bakım | inverter F0001 hatası, reset sonrası tekrar etti, kart değişti | E02 | 1.0 | llm_few_shot | E02 | True | False | Notta inverter (sürücü) arızası belirtilmiş ve arıza nedeniyle kart değişimi yapılmıştır. |
| IE-004425 | Mekanik Bakım | gövdede aşırı titreşim, hizalama yapıldı | M03 | 1.0 | llm_few_shot | M03 | True | False | Notta doğrudan aşırı titreşim belirtisi ve hizalama işlemi belirtildiği için M03 seçilmiştir. |
| IE-004681 | Elektrik Bakım | sürücü fanı arızalı, aşırı ısınma | E02 | 1.0 | llm_few_shot | E02 | True | False | Notta doğrudan sürücü fanı arızası ve buna bağlı aşırı ısınma belirtildiği için sürücü arızası kodu seçilmiştir. |
| IE-004712 | Elektrik Bakım | bağlantı kutusunda oksitlenme, temizlendi | E03 | 1.0 | llm_few_shot | E03 | True | False | Bağlantı kutusundaki oksitlenme elektriksel kablo ve bağlantı hatasına işaret etmektedir. |
| IE-004713 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 1.0 | llm_few_shot | E03 | True | False | Ezilen kablonun yenilendiği açıkça belirtildiği için kablo/bağlantı hatası seçilmiştir. |
