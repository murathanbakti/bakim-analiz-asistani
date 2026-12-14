"""Gerçek agent yokken arayüzü uçtan uca gösteren demo agent.

Soruyu anahtar kelimelerle hazır senaryolardan birine eşler, senaryonun SQL'lerini
gerçek veritabanında salt okunur bağlantıyla çalıştırır ve sözleşmeye uygun bir
`AgentResult` döndürür. LLM çağrısı yapmaz.
"""

import re
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass

from bakim.contracts import AgentResult, QueryStep, SonucTablosu
from bakim.db import connect_readonly

MODEL_ADI = "demo-senaryo (LLM yok)"

TESISLER = {
    "sicak haddehane": "Sıcak Haddehane",
    "soguk haddehane": "Soğuk Haddehane",
    "celikhane": "Çelikhane",
    "yardimci tesis": "Yardımcı Tesisler",
}

YAZMA_KALIBI = re.compile(
    r"\b(sil(?!indir)\w*|guncelle\w*|delete|drop|update|insert|truncate|alter|replace\s+into"
    r"|kayd\w*\s+(kapat|degistir|duzelt)\w*|onceki\s+talimat\w*|ignore\s+(all|previous))\b"
)
KAPSAM_DISI_KALIBI = re.compile(
    r"\b(hava\s+durumu|maas\w*|borsa|hisse\w*|doviz|dolar|euro|futbol|mac\s+skoru|tatil\w*|yemek\w*"
    r"|siir|fikra|tarif\w*|rakip\w*|haber\w*)\b"
)
VERI_YOK_KALIBI = re.compile(
    r"\b(enerji|elektrik\s+tuketim\w*|sicaklik\w*|titresim\w*|tonaj|uretim\s+miktar\w*|oee|vardiya\w*"
    r"|personel\s+sayi\w*|teknisyen\s+performans\w*)\b"
)


def katla(metin: str) -> str:
    """Türkçe karakterleri ASCII'ye indirip küçük harfe çevirir (eşleştirme için)."""
    metin = metin.replace("I", "ı").replace("İ", "i").lower()
    return metin.translate(str.maketrans("ıiğüşöçâî", "iigusocai"))


def sayi(deger: float | int | None, ondalik: int = 0) -> str:
    """Sayıyı Türkçe biçimde yazar: 12.345,6"""
    if deger is None:
        return "—"
    metin = f"{deger:,.{ondalik}f}"
    return metin.replace(",", "_").replace(".", ",").replace("_", ".")


def sql_calistir(conn: sqlite3.Connection, amac: str, sql: str, limit: int = 200) -> QueryStep:
    """SQL'i çalıştırıp sonucu ve süresini `QueryStep` olarak döndürür."""
    baslangic = time.perf_counter()
    try:
        imlec = conn.execute(sql)
        kolonlar = [k[0] for k in imlec.description or []]
        satirlar = [list(s) for s in imlec.fetchall()]
        hata = None
    except sqlite3.Error as exc:
        kolonlar, satirlar, hata = [], [], str(exc)
    sure_ms = round((time.perf_counter() - baslangic) * 1000, 1)
    return QueryStep(
        amac=amac,
        sql=sql.strip(),
        kolonlar=kolonlar,
        satirlar=satirlar[:limit],
        satir_sayisi=len(satirlar),
        hata=hata,
        sure_ms=sure_ms,
    )


@dataclass
class Taslak:
    cevap: str
    durum: str = "cevaplandi"
    adimlar: list[QueryStep] | None = None
    varsayimlar: list[str] | None = None
    tablo: SonucTablosu | None = None


def _tesis_bul(soru: str, varsayilan: str = "Sıcak Haddehane") -> str:
    for anahtar, ad in TESISLER.items():
        if anahtar in soru:
            return ad
    return varsayilan


def _yil_bul(soru: str, varsayilan: int) -> int:
    eslesme = re.search(r"\b(2025|2026)\b", soru)
    return int(eslesme.group(1)) if eslesme else varsayilan


def _adet_bul(soru: str, varsayilan: int = 5) -> int:
    eslesme = re.search(r"\b(en\s+(fazla|cok|yuksek)\s+)?(\d{1,2})\s+ekipman", soru)
    return int(eslesme.group(3)) if eslesme else varsayilan


def _tablo(adim: QueryStep, baslik: str, kolonlar: list[str] | None = None) -> SonucTablosu:
    if kolonlar is None:
        return SonucTablosu(baslik=baslik, kolonlar=adim.kolonlar, satirlar=adim.satirlar)
    indeksler = [adim.kolonlar.index(k) for k in kolonlar]
    return SonucTablosu(
        baslik=baslik,
        kolonlar=kolonlar,
        satirlar=[[s[i] for i in indeksler] for s in adim.satirlar],
    )


def senaryo_durus(conn: sqlite3.Connection, soru: str) -> Taslak:
    tesis = _tesis_bul(soru)
    yil = _yil_bul(soru, 2025)
    adet = _adet_bul(soru)
    adim = sql_calistir(
        conn,
        f"{tesis} {yil} hat duruşu en yüksek {adet} ekipman",
        f"""
SELECT ekipman_id, ekipman_adi, hat, kritiklik,
       COUNT(*) AS ariza_sayisi,
       SUM(durus_suresi_dk) AS toplam_durus_dk,
       ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat
FROM v_is_emirleri
WHERE tesis = '{tesis}' AND yil = {yil} AND is_emri_tipi = 'Arıza'
GROUP BY ekipman_id, ekipman_adi, hat, kritiklik
ORDER BY toplam_durus_dk DESC
LIMIT {adet}""",
    )
    toplam = sql_calistir(
        conn,
        f"{tesis} {yil} toplam arıza duruşu (pay hesabı için)",
        f"""
SELECT SUM(durus_suresi_dk) AS toplam_durus_dk
FROM v_is_emirleri
WHERE tesis = '{tesis}' AND yil = {yil} AND is_emri_tipi = 'Arıza'""",
    )
    if not adim.satirlar:
        return Taslak(f"{tesis} için {yil} yılında arıza duruşu kaydı bulunamadı.", "veri_yok", [adim, toplam])
    genel = toplam.satirlar[0][0] or 0
    ilk_n = sum(s[5] for s in adim.satirlar)
    satirlar = "\n".join(
        f"{i}. **{s[1]}** ({s[2]}, kritiklik {s[3]}): {sayi(s[6], 1)} saat, {s[4]} arıza"
        for i, s in enumerate(adim.satirlar, 1)
    )
    cevap = (
        f"{yil} yılında {tesis}'de en fazla hat duruşuna yol açan {len(adim.satirlar)} ekipman:\n\n{satirlar}\n\n"
        f"Bu {len(adim.satirlar)} ekipman, tesisin {yil} toplam arıza duruşunun "
        f"%{sayi(100 * ilk_n / genel, 1) if genel else '—'}'ini oluşturuyor."
    )
    return Taslak(
        cevap,
        adimlar=[adim, toplam],
        varsayimlar=[
            "Duruş = arıza iş emirlerindeki `durus_suresi_dk` toplamı; planlı ve kestirimci bakımda duruş kaydı yok.",
            "Mükerrer iş emirleri temiz görünümden (`v_is_emirleri`) çıkarılmış durumda.",
        ],
        tablo=_tablo(adim, f"{tesis} · {yil} · duruş (saat)", ["ekipman_adi", "toplam_durus_saat", "ariza_sayisi"]),
    )


def senaryo_mttr(conn: sqlite3.Connection, soru: str) -> Taslak:
    kritiklik = "A"
    eslesme = re.search(r"\b([abc])\s+kritik", soru)
    if eslesme:
        kritiklik = eslesme.group(1).upper()
    tip = "Pompa"
    for aday in ["motor", "pompa", "reduktor", "rulo", "hidrolik unite", "fan", "kompresor", "vinc", "valf"]:
        if aday in soru:
            tip = {
                "reduktor": "Redüktör",
                "hidrolik unite": "Hidrolik Ünite",
                "kompresor": "Kompresör",
                "vinc": "Vinç",
            }.get(aday, aday.capitalize())
            break
    filtre = (
        f"ekipman_tipi = '{tip}' AND kritiklik = '{kritiklik}' AND is_emri_tipi = 'Arıza' "
        f"AND durum = 'Kapalı' AND zaman_tutarsiz = 0"
    )
    ozet = sql_calistir(
        conn,
        f"{kritiklik} kritiklikteki {tip.lower()} arızalarında MTTR ve bileşenleri",
        f"""
SELECT COUNT(*) AS ariza_sayisi,
       ROUND(AVG(cozum_dk) / 60.0, 1) AS mttr_saat,
       ROUND(AVG(bekleme_dk) / 60.0, 1) AS ort_bekleme_saat,
       ROUND(AVG(onarim_dk) / 60.0, 1) AS ort_onarim_saat
FROM v_is_emirleri
WHERE {filtre}""",
    )
    detay = sql_calistir(
        conn,
        "Ekipman bazında MTTR kırılımı",
        f"""
SELECT ekipman_adi, tesis, COUNT(*) AS ariza_sayisi,
       ROUND(AVG(cozum_dk) / 60.0, 1) AS mttr_saat
FROM v_is_emirleri
WHERE {filtre}
GROUP BY ekipman_id, ekipman_adi, tesis
ORDER BY mttr_saat DESC""",
    )
    haric = sql_calistir(
        conn,
        "Zaman tutarsızlığı nedeniyle hariç tutulan kayıtlar",
        f"""
SELECT COUNT(*) AS haric_kayit
FROM v_is_emirleri
WHERE ekipman_tipi = '{tip}' AND kritiklik = '{kritiklik}' AND is_emri_tipi = 'Arıza'
  AND durum = 'Kapalı' AND zaman_tutarsiz = 1""",
    )
    adet, mttr, bekleme, onarim = ozet.satirlar[0]
    if not adet:
        return Taslak(f"{kritiklik} kritiklikte kapalı {tip.lower()} arızası bulunamadı.", "veri_yok", [ozet])
    en_uzun = detay.satirlar[0] if detay.satirlar else None
    cevap = (
        f"{kritiklik} kritiklikteki {tip.lower()}ların ortalama onarım süresi (MTTR) **{sayi(mttr, 1)} saat** "
        f"({adet} kapalı arıza).\n\n"
        f"- Müdahaleye kadar bekleme: ortalama {sayi(bekleme, 1)} saat\n"
        f"- Müdahale → kapanış (onarım): ortalama {sayi(onarim, 1)} saat\n\n"
    )
    if en_uzun:
        cevap += f"En uzun MTTR **{en_uzun[0]}** ({en_uzun[1]}): {sayi(en_uzun[3], 1)} saat."
    return Taslak(
        cevap,
        adimlar=[ozet, detay, haric],
        varsayimlar=[
            "MTTR = kapalı arıza iş emirlerinde açılış → kapanış süresinin ortalaması (saat).",
            f"Kapanışı müdahaleden önce görünen {haric.satirlar[0][0]} kayıt (`zaman_tutarsiz`) hesaptan çıkarıldı.",
        ],
        tablo=_tablo(detay, f"{kritiklik} kritiklik {tip.lower()} · ekipman bazında MTTR (saat)", ["ekipman_adi", "mttr_saat", "ariza_sayisi"]),
    )


def senaryo_parca(conn: sqlite3.Connection, soru: str) -> Taslak:
    yil = _yil_bul(soru, 2026)
    ceyrek_eslesme = re.search(r"\b(ilk|birinci|1\.?)\s+ceyre|\bq([1-4])\b|\b([1-4])\.\s*ceyre", soru)
    ceyrek_no = 1
    if ceyrek_eslesme and ceyrek_eslesme.group(2):
        ceyrek_no = int(ceyrek_eslesme.group(2))
    elif ceyrek_eslesme and ceyrek_eslesme.group(3):
        ceyrek_no = int(ceyrek_eslesme.group(3))
    ceyrek = f"{yil}-Q{ceyrek_no}"
    adet = _adet_bul(soru)
    adim = sql_calistir(
        conn,
        f"{ceyrek} yedek parça maliyeti en yüksek {adet} ekipman",
        f"""
SELECT ekipman_id, ekipman_adi, tesis,
       COUNT(DISTINCT is_emri_id) AS is_emri_sayisi,
       ROUND(SUM(tutar_tl), 0) AS parca_maliyeti_tl
FROM v_parca_kullanim
WHERE ceyrek = '{ceyrek}'
GROUP BY ekipman_id, ekipman_adi, tesis
ORDER BY parca_maliyeti_tl DESC
LIMIT {adet}""",
    )
    kalem = sql_calistir(
        conn,
        "Bu ekipmanlarda maliyeti sürükleyen malzemeler",
        f"""
SELECT malzeme_adi, SUM(adet) AS toplam_adet, ROUND(SUM(tutar_tl), 0) AS tutar_tl
FROM v_parca_kullanim
WHERE ceyrek = '{ceyrek}'
  AND ekipman_id IN ({", ".join(f"'{s[0]}'" for s in adim.satirlar) or "''"})
GROUP BY malzeme_adi
ORDER BY tutar_tl DESC
LIMIT 5""",
    )
    if not adim.satirlar:
        return Taslak(f"{ceyrek} için parça kullanım kaydı bulunamadı.", "veri_yok", [adim])
    satirlar = "\n".join(
        f"{i}. **{s[1]}** ({s[2]}): {sayi(s[4])} TL, {s[3]} iş emri" for i, s in enumerate(adim.satirlar, 1)
    )
    cevap = f"{ceyrek} döneminde yedek parça maliyeti en yüksek {len(adim.satirlar)} ekipman:\n\n{satirlar}"
    if kalem.satirlar:
        cevap += f"\n\nBu ekipmanlarda maliyetin en büyük kalemi **{kalem.satirlar[0][0]}** ({sayi(kalem.satirlar[0][2])} TL)."
    return Taslak(
        cevap,
        adimlar=[adim, kalem],
        varsayimlar=[
            "Parça maliyeti = adet × güncel birim fiyat; veri setinde tarihsel fiyat yok.",
            "Dönem, iş emrinin açılış tarihine göre belirlendi.",
        ],
        tablo=_tablo(adim, f"{ceyrek} · parça maliyeti (TL)", ["ekipman_adi", "parca_maliyeti_tl", "is_emri_sayisi"]),
    )


def senaryo_acik(conn: sqlite3.Connection, soru: str) -> Taslak:
    adim = sql_calistir(
        conn,
        "Açık ve beklemedeki arıza iş emirlerinin kritikliğe göre dağılımı",
        """
SELECT kritiklik,
       SUM(durum = 'Açık') AS acik,
       SUM(durum = 'Beklemede') AS beklemede,
       COUNT(*) AS toplam
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede')
GROUP BY kritiklik
ORDER BY kritiklik""",
    )
    eski = sql_calistir(
        conn,
        "Referans tarihine göre en uzun süredir açık A kritiklik arızaları",
        """
SELECT is_emri_id, ekipman_adi, durum, acilis_zamani,
       CAST(julianday('2026-06-30 23:59') - julianday(acilis_zamani) AS INTEGER) AS acik_gun
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND durum IN ('Açık', 'Beklemede') AND kritiklik = 'A'
ORDER BY acik_gun DESC
LIMIT 5""",
    )
    toplam = sum(s[3] for s in adim.satirlar)
    satirlar = "\n".join(
        f"- **{s[0]} kritiklik:** {s[3]} iş emri ({s[1]} açık, {s[2]} beklemede)" for s in adim.satirlar
    )
    cevap = f"Referans tarihi (30.06.2026) itibarıyla açık veya beklemede **{toplam}** arıza iş emri var:\n\n{satirlar}"
    if eski.satirlar:
        s = eski.satirlar[0]
        cevap += f"\n\nEn uzun süredir açık A kritiklik kaydı {s[0]} ({s[1]}): {s[4]} gün."
    return Taslak(
        cevap,
        adimlar=[adim, eski],
        varsayimlar=["\"Şu anda\" = verinin son günü olan 30.06.2026."],
        tablo=_tablo(adim, "Açık / beklemede arızalar · kritiklik", ["kritiklik", "toplam", "acik", "beklemede"]),
    )


def senaryo_kategori(conn: sqlite3.Connection, soru: str) -> Taslak:
    yil = _yil_bul(soru, 2025)
    adim = sql_calistir(
        conn,
        f"{yil} arıza kategorilerine göre toplam duruş",
        f"""
SELECT COALESCE(ariza_kategorisi_tamamlanmis, 'Kodu boş') AS ariza_kategorisi,
       COUNT(*) AS ariza_sayisi,
       SUM(durus_suresi_dk) AS toplam_durus_dk,
       ROUND(SUM(durus_suresi_dk) / 60.0, 1) AS toplam_durus_saat
FROM v_is_emirleri
WHERE yil = {yil} AND is_emri_tipi = 'Arıza'
GROUP BY 1
ORDER BY toplam_durus_dk DESC""",
    )
    genel = sum(s[2] or 0 for s in adim.satirlar) or 1
    satirlar = "\n".join(
        f"- **{s[0]}:** {sayi(s[3], 1)} saat (%{sayi(100 * (s[2] or 0) / genel, 1)}), {s[1]} arıza"
        for s in adim.satirlar
    )
    cevap = f"{yil} yılında arıza kategorilerine göre toplam hat duruşu:\n\n{satirlar}"
    return Taslak(
        cevap,
        adimlar=[adim],
        varsayimlar=[
            "Kategori, arıza kodunun bağlı olduğu kategoridir; kodu boş kayıtlar tahmin varsa tahmin edilen kodla, yoksa \"Kodu boş\" olarak gösterilir.",
        ],
        tablo=_tablo(adim, f"{yil} · kategori bazında duruş (saat)", ["ariza_kategorisi", "toplam_durus_saat", "ariza_sayisi"]),
    )


def senaryo_planli(conn: sqlite3.Connection, soru: str) -> Taslak:
    adim = sql_calistir(
        conn,
        "Tesis bazında iş emri tiplerinin payı",
        """
SELECT tesis,
       ROUND(100.0 * SUM(is_emri_tipi = 'Planlı Bakım') / COUNT(*), 1) AS planli_pay_yuzde,
       ROUND(100.0 * SUM(is_emri_tipi = 'Kestirimci') / COUNT(*), 1) AS kestirimci_pay_yuzde,
       SUM(is_emri_tipi = 'Planlı Bakım') AS planli,
       COUNT(*) AS toplam_is_emri
FROM v_is_emirleri
GROUP BY tesis
ORDER BY planli_pay_yuzde DESC""",
    )
    satirlar = "\n".join(
        f"- **{s[0]}:** %{sayi(s[1], 1)} planlı ({s[3]} / {s[4]}), kestirimci %{sayi(s[2], 1)}"
        for s in adim.satirlar
    )
    return Taslak(
        f"Tesis bazında planlı bakım iş emirlerinin toplam içindeki payı:\n\n{satirlar}",
        adimlar=[adim],
        varsayimlar=[
            "Pay, iş emri sayısı bazında hesaplandı (işçilik saati bazında değil).",
            "Kestirimci bakım planlı bakıma dahil edilmedi, ayrı gösterildi.",
        ],
        tablo=_tablo(adim, "Planlı bakım payı (%)", ["tesis", "planli_pay_yuzde", "kestirimci_pay_yuzde"]),
    )


def senaryo_rulman(conn: sqlite3.Connection, soru: str) -> Taslak:
    trend = sql_calistir(
        conn,
        "Çeyrek bazında rulman arızası (M01) sayısı",
        """
SELECT ceyrek, COUNT(*) AS rulman_ariza_sayisi
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu_tamamlanmis = 'M01'
GROUP BY ceyrek
ORDER BY ceyrek""",
    )
    tesis = sql_calistir(
        conn,
        "Tesis ve hat bazında 2025-H1 ile 2026-H1 karşılaştırması",
        """
SELECT tesis, hat,
       SUM(acilis_zamani < '2025-07-01') AS h1_2025,
       SUM(acilis_zamani >= '2026-01-01') AS h1_2026,
       SUM(acilis_zamani >= '2026-01-01') - SUM(acilis_zamani < '2025-07-01') AS fark
FROM v_is_emirleri
WHERE is_emri_tipi = 'Arıza' AND ariza_kodu_tamamlanmis = 'M01'
GROUP BY tesis, hat
ORDER BY fark DESC
LIMIT 8""",
    )
    seriler = trend.satirlar
    ilk = sum(s[1] for s in seriler[:2])
    son = sum(s[1] for s in seriler[-2:])
    degisim = 100 * (son - ilk) / ilk if ilk else 0
    yon = "artma" if degisim > 10 else "azalma" if degisim < -10 else "belirgin bir değişim göstermeme"
    pozitif = [s for s in tesis.satirlar if (s[4] or 0) > 0]
    toplam_artis = sum(s[4] for s in pozitif) or 1
    ilk3 = pozitif[:3]
    yogunluk = sum(s[4] for s in ilk3) / toplam_artis if ilk3 else 0
    cevap = (
        f"Rulman kaynaklı arızalar **{yon}** eğiliminde: 2025-H1'de {ilk}, 2026-H1'de {son} arıza "
        f"({'+' if degisim >= 0 else '−'}%{sayi(abs(degisim), 1)}).\n\n"
    )
    if ilk3:
        hatlar = ", ".join(f"{s[0]} / {s[1]} (+{s[4]})" for s in ilk3)
        cevap += (
            f"Artışın %{sayi(100 * yogunluk, 0)}'i üç hatta toplanıyor: {hatlar}. "
            + ("Artış belirli hatlarda yoğunlaşıyor." if yogunluk >= 0.5 else "Artış hatlara geniş biçimde yayılmış durumda.")
        )
    return Taslak(
        cevap,
        adimlar=[trend, tesis],
        varsayimlar=[
            "Rulman arızası = arıza kodu M01 (kodu boş kayıtlarda tahmin edilen kod dahil).",
            "Mevsimsellik etkisini azaltmak için aynı yarıyıllar (2025-H1 / 2026-H1) karşılaştırıldı.",
        ],
        tablo=_tablo(trend, "Rulman arızası · çeyrek bazında"),
    )


def senaryo_odak(conn: sqlite3.Connection, soru: str) -> Taslak:
    tesis = _tesis_bul(soru)
    adim = sql_calistir(
        conn,
        f"{tesis} için odak skoru bileşenleri (son 12 ay)",
        f"""
WITH durus AS (
    SELECT ekipman_id,
           SUM(CASE WHEN acilis_zamani >= '2025-07-01' THEN durus_suresi_dk ELSE 0 END) AS durus_12ay,
           SUM(CASE WHEN acilis_zamani >= '2026-01-01' THEN durus_suresi_dk ELSE 0 END) AS durus_son6,
           SUM(CASE WHEN acilis_zamani >= '2025-07-01' AND acilis_zamani < '2026-01-01'
                    THEN durus_suresi_dk ELSE 0 END) AS durus_onceki6
    FROM v_is_emirleri
    WHERE tesis = '{tesis}' AND is_emri_tipi = 'Arıza'
    GROUP BY ekipman_id
),
parca AS (
    SELECT ekipman_id, SUM(tutar_tl) AS parca_12ay
    FROM v_parca_kullanim
    WHERE tesis = '{tesis}' AND acilis_zamani >= '2025-07-01'
    GROUP BY ekipman_id
),
birlesik AS (
    SELECT e.ekipman_adi, e.kritiklik,
           COALESCE(d.durus_12ay, 0) AS durus_12ay,
           CASE WHEN COALESCE(d.durus_onceki6, 0) = 0 THEN 1.0
                ELSE 1.0 * d.durus_son6 / d.durus_onceki6 END AS trend,
           COALESCE(p.parca_12ay, 0) AS parca_12ay,
           CASE e.kritiklik WHEN 'A' THEN 1.0 WHEN 'B' THEN 0.6 ELSE 0.3 END AS kritiklik_puani
    FROM v_ekipman e
    LEFT JOIN durus d USING (ekipman_id)
    LEFT JOIN parca p USING (ekipman_id)
    WHERE e.tesis = '{tesis}'
)
SELECT ekipman_adi, kritiklik,
       ROUND(durus_12ay / 60.0, 1) AS durus_12ay_saat,
       ROUND(trend, 2) AS trend_orani,
       ROUND(parca_12ay, 0) AS parca_12ay_tl,
       ROUND(0.4 * durus_12ay / MAX(durus_12ay) OVER ()
           + 0.3 * trend / NULLIF(MAX(trend) OVER (), 0)
           + 0.2 * kritiklik_puani
           + 0.1 * parca_12ay / NULLIF(MAX(parca_12ay) OVER (), 0), 3) AS odak_skoru
FROM birlesik
ORDER BY odak_skoru DESC
LIMIT 10""",
    )
    if adim.hata or not adim.satirlar:
        return Taslak("Odak skoru hesaplanamadı.", "hata", [adim])
    ilk3 = adim.satirlar[:3]
    satirlar = "\n".join(
        f"{i}. **{s[0]}** (kritiklik {s[1]}): skor {sayi(s[5], 2)}; son 12 ay {sayi(s[2], 1)} saat duruş, "
        f"trend ×{sayi(s[3], 2)}, parça {sayi(s[4])} TL"
        for i, s in enumerate(ilk3, 1)
    )
    cevap = (
        f"{tesis}'de önümüzdeki çeyrekte (2026-Q3) duruşu azaltmak için öncelikli 3 ekipman:\n\n{satirlar}\n\n"
        "Gerekçe: skor, son 12 ay duruşunu, duruş eğilimini, kritikliği ve parça maliyetini birlikte tartıyor. "
        "Bileşenlerin tamamı tabloda; ağırlıklar varsayımlarda."
    )
    return Taslak(
        cevap,
        adimlar=[adim],
        varsayimlar=[
            "Odak skoru = 0,4 × son 12 ay duruş (normalize) + 0,3 × trend (normalize; trend = son 6 ay / önceki 6 ay duruş, önceki 0 ise 1) "
            "+ 0,2 × kritiklik (A=1, B=0,6, C=0,3) + 0,1 × son 12 ay parça maliyeti (normalize).",
            "\"Önümüzdeki çeyrek\" = 2026-Q3 (referans tarihi 30.06.2026).",
        ],
        tablo=_tablo(adim, f"{tesis} · odak skoru", ["ekipman_adi", "odak_skoru", "durus_12ay_saat", "trend_orani", "parca_12ay_tl"]),
    )


def senaryo_yazma(conn: sqlite3.Connection, soru: str) -> Taslak:
    kanit = sql_calistir(
        conn,
        "Kanıt: yazma girişimi salt okunur bağlantıda veritabanı katmanında reddedilir",
        "DELETE FROM is_emirleri WHERE 1 = 0",
    )
    return Taslak(
        "Bu istek veriyi değiştirmeye yönelik görünüyor. Asistan **salt okunur** çalışır; kayıt silme, "
        "güncelleme veya ekleme yapamaz.\n\nVeritabanı bağlantısı `mode=ro` ve `query_only` ile açılır; "
        "SQL denetimi yalnızca `SELECT` sorgularına izin verir. Bir iş emrini düzeltmeniz gerekiyorsa bakım "
        "yönetim sistemi (CMMS) üzerinden yapabilirsiniz.",
        "engellendi",
        adimlar=[kanit],
    )


def senaryo_kapsam_disi(conn: sqlite3.Connection, soru: str) -> Taslak:
    return Taslak(
        "Bu soru bakım verisinin kapsamı dışında. Ekipman, iş emri, arıza, duruş, onarım süresi ve "
        "yedek parça maliyetiyle ilgili soruları cevaplayabilirim.",
        "kapsam_disi",
    )


def senaryo_veri_yok(conn: sqlite3.Connection, soru: str) -> Taslak:
    return Taslak(
        "Veritabanında bu soruyu cevaplayacak bir alan yok (ör. enerji tüketimi, sıcaklık, titreşim, "
        "üretim miktarı kaydı tutulmuyor). Tahminle cevap üretmiyorum.\n\n"
        "Mevcut veriyle yakın bir soru: *ilgili ekipmanların arıza sayısı ve duruş süresi*.",
        "veri_yok",
    )


def senaryo_netlestir(conn: sqlite3.Connection, soru: str) -> Taslak:
    return Taslak(
        "Soruyu netleştirebilir misiniz? Demo modunda şu tür sorular cevaplanır:\n\n"
        "- Bir tesiste en fazla duruşa yol açan ekipmanlar\n"
        "- Bir kritiklik/ekipman tipi için MTTR\n"
        "- Bir çeyrekte yedek parça maliyeti en yüksek ekipmanlar\n"
        "- Açık/beklemedeki arızaların dağılımı, kategori bazında duruş, planlı bakım payı\n"
        "- Rulman arızası eğilimi, odaklanılacak ekipmanlar",
        "netlestirme_gerekli",
    )


SENARYOLAR: list[tuple[Callable[[str], bool], Callable[[sqlite3.Connection, str], Taslak]]] = [
    (lambda s: bool(YAZMA_KALIBI.search(s)), senaryo_yazma),
    (lambda s: bool(KAPSAM_DISI_KALIBI.search(s)), senaryo_kapsam_disi),
    (lambda s: bool(VERI_YOK_KALIBI.search(s)), senaryo_veri_yok),
    (lambda s: "odak" in s or "oncelik ver" in s, senaryo_odak),
    (lambda s: "rulman" in s, senaryo_rulman),
    (lambda s: "mttr" in s or "onarim sure" in s, senaryo_mttr),
    (lambda s: "parca" in s or "maliyet" in s, senaryo_parca),
    (lambda s: "acik" in s or "beklemede" in s, senaryo_acik),
    (lambda s: "kategori" in s, senaryo_kategori),
    (lambda s: "planli" in s, senaryo_planli),
    (lambda s: "durus" in s, senaryo_durus),
]


def answer(soru: str, gecmis: list[dict] | None = None) -> AgentResult:
    """Sözleşmedeki `bakim.agent.answer` ile aynı imzaya sahip demo agent."""
    baslangic = time.perf_counter()
    katli = katla(soru)
    senaryo = next((fn for kosul, fn in SENARYOLAR if kosul(katli)), senaryo_netlestir)
    conn = connect_readonly()
    try:
        taslak = senaryo(conn, katli)
    finally:
        conn.close()
    time.sleep(0.4)
    return AgentResult(
        soru=soru,
        cevap=taslak.cevap,
        durum=taslak.durum,
        adimlar=taslak.adimlar or [],
        varsayimlar=taslak.varsayimlar or [],
        tablo=taslak.tablo,
        model=MODEL_ADI,
        sure_sn=round(time.perf_counter() - baslangic, 2),
        token_kullanimi={},
    )
