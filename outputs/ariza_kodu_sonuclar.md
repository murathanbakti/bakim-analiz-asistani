# Arıza kodu tahmini: sayısal sonuçlar

Bu dosya `uv run python scripts/predict_codes.py` ile üretilir.

- Etiketli arıza: 3324, farklı çekirdek ifade: 51
- LLM alt kümesi: 204 satır, 51 çekirdek ifade; tüm yöntemlerin cevap verdiği karşılaştırma kümesi: 204 satır
- LLM koşuldu: evet (model `gemini-3.8-flash`, 3 oy, çıktı modu `json_schema`, 0 yeni çağrı, 1224 önbellekten, 0 hata {}, cevap oranı {'llm_zero_shot': 1.0, 'llm_few_shot': 1.0}, cevapsız kalan satırların sınıfları {})
- Sızıntılı referans (rastgele bölme, TF-IDF) accuracy: 1.0
- Seçilen yöntem: `llm_few_shot`, insan onayı eşiği: 0.6 (kaynak: karsilastirma_kumesi); yedek `tfidf_lr_ekip` eşiği: 0.6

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

## Güven eşiği tablosu: `llm_few_shot` (karsilastirma_kumesi)

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.3 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.4 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.5 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.6 | 0.961 | 196 | 1.0 | 0 | 8 |
| 0.7 | 0.902 | 184 | 1.0 | 0 | 20 |
| 0.75 | 0.824 | 168 | 1.0 | 0 | 36 |
| 0.8 | 0.804 | 164 | 1.0 | 0 | 40 |
| 0.85 | 0.765 | 156 | 1.0 | 0 | 48 |
| 0.9 | 0.686 | 140 | 1.0 | 0 | 64 |
| 0.95 | 0.431 | 88 | 1.0 | 0 | 116 |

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

### Eşik tablosu, karşılaştırma kümesi: `tfidf_lr`

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 204 | 0.804 | 40 | 0 |
| 0.3 | 0.863 | 176 | 0.886 | 20 | 28 |
| 0.4 | 0.706 | 144 | 0.972 | 4 | 60 |
| 0.5 | 0.667 | 136 | 1.0 | 0 | 68 |
| 0.6 | 0.647 | 132 | 1.0 | 0 | 72 |
| 0.7 | 0.569 | 116 | 1.0 | 0 | 88 |
| 0.75 | 0.49 | 100 | 1.0 | 0 | 104 |
| 0.8 | 0.333 | 68 | 1.0 | 0 | 136 |
| 0.85 | 0.255 | 52 | 1.0 | 0 | 152 |
| 0.9 | 0.157 | 32 | 1.0 | 0 | 172 |
| 0.95 | 0.059 | 12 | 1.0 | 0 | 192 |

### Eşik tablosu, karşılaştırma kümesi: `tfidf_lr_ekip`

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 204 | 0.902 | 20 | 0 |
| 0.3 | 0.961 | 196 | 0.939 | 12 | 8 |
| 0.4 | 0.941 | 192 | 0.958 | 8 | 12 |
| 0.5 | 0.843 | 172 | 0.977 | 4 | 32 |
| 0.6 | 0.804 | 164 | 1.0 | 0 | 40 |
| 0.7 | 0.765 | 156 | 1.0 | 0 | 48 |
| 0.75 | 0.725 | 148 | 1.0 | 0 | 56 |
| 0.8 | 0.686 | 140 | 1.0 | 0 | 64 |
| 0.85 | 0.588 | 120 | 1.0 | 0 | 84 |
| 0.9 | 0.431 | 88 | 1.0 | 0 | 116 |
| 0.95 | 0.314 | 64 | 1.0 | 0 | 140 |

### Eşik tablosu, karşılaştırma kümesi: `llm_zero_shot`

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 204 | 0.961 | 8 | 0 |
| 0.3 | 1.0 | 204 | 0.961 | 8 | 0 |
| 0.4 | 1.0 | 204 | 0.961 | 8 | 0 |
| 0.5 | 1.0 | 204 | 0.961 | 8 | 0 |
| 0.6 | 0.922 | 188 | 1.0 | 0 | 16 |
| 0.7 | 0.863 | 176 | 1.0 | 0 | 28 |
| 0.75 | 0.784 | 160 | 1.0 | 0 | 44 |
| 0.8 | 0.765 | 156 | 1.0 | 0 | 48 |
| 0.85 | 0.725 | 148 | 1.0 | 0 | 56 |
| 0.9 | 0.647 | 132 | 1.0 | 0 | 72 |
| 0.95 | 0.431 | 88 | 1.0 | 0 | 116 |

### Eşik tablosu, karşılaştırma kümesi: `llm_few_shot`

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.3 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.4 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.5 | 1.0 | 204 | 1.0 | 0 | 0 |
| 0.6 | 0.961 | 196 | 1.0 | 0 | 8 |
| 0.7 | 0.902 | 184 | 1.0 | 0 | 20 |
| 0.75 | 0.824 | 168 | 1.0 | 0 | 36 |
| 0.8 | 0.804 | 164 | 1.0 | 0 | 40 |
| 0.85 | 0.765 | 156 | 1.0 | 0 | 48 |
| 0.9 | 0.686 | 140 | 1.0 | 0 | 64 |
| 0.95 | 0.431 | 88 | 1.0 | 0 | 116 |

### Eşik tablosu, tüm etiketli veri: `tfidf_lr_ekip` (yedek yöntem)

| esik | kapsam | otomatik_n | otomatik_dogruluk | otomatik_hata | insan_onayi_n |
|---|---|---|---|---|---|
| 0.0 | 1.0 | 3324 | 0.904 | 319 | 0 |
| 0.3 | 0.961 | 3196 | 0.94 | 191 | 128 |
| 0.4 | 0.946 | 3143 | 0.956 | 138 | 181 |
| 0.5 | 0.824 | 2738 | 0.978 | 61 | 586 |
| 0.6 | 0.803 | 2669 | 1.0 | 0 | 655 |
| 0.7 | 0.754 | 2506 | 1.0 | 0 | 818 |
| 0.75 | 0.702 | 2335 | 1.0 | 0 | 989 |
| 0.8 | 0.684 | 2273 | 1.0 | 0 | 1051 |
| 0.85 | 0.584 | 1941 | 1.0 | 0 | 1383 |
| 0.9 | 0.437 | 1454 | 1.0 | 0 | 1870 |
| 0.95 | 0.346 | 1151 | 1.0 | 0 | 2173 |

### `llm_zero_shot` yanlışları (karşılaştırma kümesi)

| temiz | gercek | tahmin | adet |
|---|---|---|---|
| HIDROLIK BASINÇ 80 BARA DÜŞÜYOR, POMPA CONTASI YENILENDI | H02 | M04 | 1 |
| basınç tutmuyor conta değişti | H02 | M04 | 4 |
| hidrolik basınç 80 bara düşüyor, pompa contası yenilendi | H02 | M04 | 3 |

## Kodu boş 25 kayıt için tahminler

| is_emri_id | ekip | temiz | tahmin_edilen_kod | guven_skoru | yontem | bilinen_ifade_kodu | ekip_uyumlu | insan_onayi |
|---|---|---|---|---|---|---|---|---|
| IE-000054 | Mekanik Bakım | RULMAN KAFESI KIRIK | M01 | 0.9975 | llm_few_shot | M01 | True | False |
| IE-000067 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 0.9995 | llm_few_shot | E03 | True | False |
| IE-000132 | Mekanik Bakım | TITREŞIM VAR AMA KAYNAĞI BULUNAMADI, IZLEMEYE ALINDI | M03 | 0.9973 | llm_few_shot | M03 | True | False |
| IE-000579 | Elektrik Bakım | sürücü fanı arızalı, aşırı ısınma | E02 | 0.9994 | llm_few_shot | E02 | True | False |
| IE-000748 | Elektrik Bakım | sargı kısa devre, motor değiştirildi | E01 | 0.9993 | llm_few_shot | E01 | True | False |
| IE-000919 | Elektrik Bakım | sargı kısa devre, motor değiştirildi | E01 | 0.9993 | llm_few_shot | E01 | True | False |
| IE-001270 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 0.9995 | llm_few_shot | E03 | True | False |
| IE-001420 | Mekanik Bakım | hortum çatlamış, değişti yağ eklendi | H01 | 0.9973 | llm_few_shot | H01 | True | False |
| IE-002214 | Mekanik Bakım | kaplin boşluğu fazla, elastik eleman değişti | M02 | 0.998 | llm_few_shot | M02 | True | False |
| IE-002285 | Mekanik Bakım | dişli kırık diş tespit edildi | M05 | 0.998 | llm_few_shot | M05 | True | False |
| IE-002450 | Elektrik Bakım | drive overcurrent hatası | E02 | 0.9994 | llm_few_shot | E02 | True | False |
| IE-002523 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0.9977 | llm_few_shot | M01 | True | False |
| IE-002742 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0.9977 | llm_few_shot | M01 | True | False |
| IE-002826 | Mekanik Bakım | titreşim yüksek, balans yapıldı | M03 | 0.9987 | llm_few_shot | M03 | True | False |
| IE-003716 | Mekanik Bakım | gövdede aşırı titreşim, hizalama yapıldı | M03 | 0.9977 | llm_few_shot | M03 | True | False |
| IE-003749 | Mekanik Bakım | rlmn dağılmış, yenisi takıldı | M01 | 0.9977 | llm_few_shot | M01 | True | False |
| IE-003838 | Elektrik Bakım | motor sargısı yanmış | E01 | 0.9995 | llm_few_shot | E01 | True | False |
| IE-003870 | Mekanik Bakım | hidrolik kaçak, rakor sıkıldı | H01 | 0.9972 | llm_few_shot | H01 | True | False |
| IE-003968 | Mekanik Bakım | rulman kafesi kırık | M01 | 0.9975 | llm_few_shot | M01 | True | False |
| IE-004084 | Mekanik Bakım | yatakta tıkırtı, söküldü rulman bitmiş | M01 | 0.9977 | llm_few_shot | M01 | True | False |
| IE-004341 | Elektrik Bakım | inverter F0001 hatası, reset sonrası tekrar etti, kart değişti | E02 | 0.9995 | llm_few_shot | E02 | True | False |
| IE-004425 | Mekanik Bakım | gövdede aşırı titreşim, hizalama yapıldı | M03 | 0.9977 | llm_few_shot | M03 | True | False |
| IE-004681 | Elektrik Bakım | sürücü fanı arızalı, aşırı ısınma | E02 | 0.9994 | llm_few_shot | E02 | True | False |
| IE-004712 | Elektrik Bakım | bağlantı kutusunda oksitlenme, temizlendi | E03 | 0.9993 | llm_few_shot | E03 | True | False |
| IE-004713 | Elektrik Bakım | kablo ezilmiş yenilendi | E03 | 0.9995 | llm_few_shot | E03 | True | False |
