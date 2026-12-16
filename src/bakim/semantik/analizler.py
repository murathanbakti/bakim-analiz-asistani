"""Analiz araçları: `artis_testi` (yarıyıl karşılaştırması, binom testi + BH), `odak_adaylari`, `stok_durumu`."""

import math
import sqlite3
from datetime import date

from bakim.contracts import QueryStep
from bakim.semantik.metrikler import (FILTRELER, ay_kaydir, filtre_kosullari, filtre_metni, filtreleri_dogrula,
                                      meta_oku, secim, sorgu, tamsayi, tirnak)

ANLAMLILIK = 0.05
DUZEY_KOLONLARI = {"genel": [], "tesis": ["tesis"], "hat": ["tesis", "hat"], "ekipman": ["ekipman_id", "ekipman_adi", "hat"]}
EKIPMAN_FILTRELERI = ["tesis", "hat", "ekipman_tipi", "kritiklik"]
ALT_DUZEY = {"tesis": "hat", "hat": "ekipman"}
ALT_DUZEY_EN_FAZLA = 2


def binom_ust_kuyruk(k: int, n: int, p: float) -> float:
    """P(X ≥ k), X ~ Binom(n, p); log uzayında kesin toplam."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    lp, lq, ln = math.log(p), math.log1p(-p), math.lgamma(n + 1)
    toplam = sum(math.exp(ln - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq) for i in range(k, n + 1))
    return min(1.0, toplam)


def bh(p_degerleri: list[float]) -> list[float]:
    """Benjamini-Hochberg düzeltmesi: her p için q değeri."""
    m, en_kucuk = len(p_degerleri), 1.0
    sira = sorted(range(m), key=lambda i: p_degerleri[i])
    q = [1.0] * m
    for derece in range(m, 0, -1):
        i = sira[derece - 1]
        en_kucuk = min(en_kucuk, p_degerleri[i] * m / derece)
        q[i] = en_kucuk
    return q


def _p(deger: float) -> float:
    return float(f"{deger:.3g}")


def _yariyil_adi(bas: str) -> str:
    return f"h{1 if int(bas[5:7]) < 7 else 2}_{bas[:4]}"


def artis_testi(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    """Son üç yarıyılı karşılaştırır; sayım metriğinde gün ağırlıklı binom testi ve BH düzeltmesi uygular."""
    metrik = secim("metrik", argumanlar.get("metrik"), ["ariza_sayisi", "durus"], "ariza_sayisi")
    duzey = secim("duzey", argumanlar.get("duzey"), list(DUZEY_KOLONLARI), "tesis")
    izinli = [a for a, (_, destek) in FILTRELER.items() if "ie" in destek and a != "is_emri_tipi"]
    filtreler = filtreleri_dogrula(conn, argumanlar.get("filtreler"), izinli)
    meta = meta_oku(conn)
    sinirlar = [ay_kaydir(meta.ref, -17), ay_kaydir(meta.ref, -11), ay_kaydir(meta.ref, -5), meta.bitis_sonrasi]
    gunler = [(date.fromisoformat(b) - date.fromisoformat(a)).days for a, b in zip(sinirlar, sinirlar[1:])]
    adlar = [_yariyil_adi(b) for b in sinirlar[:3]]
    birim, kolon = ("1", "ariza_sayisi") if metrik == "ariza_sayisi" else ("durus_suresi_dk", "toplam_durus_dk")
    kosul = " AND ".join(["is_emri_tipi = 'Arıza'", *filtre_kosullari(filtreler), f"acilis_zamani >= '{sinirlar[0]}'"])
    tanim = (f"artis_testi: {metrik} | filtre: {filtre_metni(filtreler)} | yarıyıllar: "
             + ", ".join(f"{a} {b}…{gun} gün" for a, b, gun in zip(adlar, sinirlar, gunler)))

    adimlar = [sorgu(conn, f"SELECT ceyrek, {'COUNT(*)' if birim == '1' else 'SUM(durus_suresi_dk)'} AS {kolon}\n"
                           f"FROM v_is_emirleri\nWHERE {kosul}\nGROUP BY ceyrek\nORDER BY ceyrek", f"{tanim} | çeyreklik seri")]
    for d in (["genel"] if duzey == "genel" else ["genel", duzey]):
        adim = _duzey_adimi(conn, d, kosul, sinirlar, adlar, birim, gunler, metrik, f"{tanim} | düzey: {d} | yarıyıl karşılaştırması ve test")
        adimlar.append(adim)
    alt = ALT_DUZEY.get(duzey)
    if alt and metrik == "ariza_sayisi" and not adimlar[-1].hata:
        anahtar = DUZEY_KOLONLARI[duzey]
        degisenler = [s for s in adimlar[-1].satirlar if str(s[-1]).startswith(("anlamlı artış", "anlamlı azalış"))]
        degisenler.sort(key=lambda s: not str(s[-1]).startswith("anlamlı artış"))
        for satir in degisenler[:ALT_DUZEY_EN_FAZLA]:
            degerler, yon = satir[:len(anahtar)], "artış" if str(satir[-1]).startswith("anlamlı artış") else "azalış"
            ek = " AND ".join(f"{k} = '{str(v).replace(chr(39), chr(39) * 2)}'" for k, v in zip(anahtar, degerler))
            etiket = " / ".join(str(v) for v in degerler)
            adimlar.append(_duzey_adimi(
                conn, alt, f"{kosul} AND {ek}", sinirlar, adlar, birim, gunler, metrik,
                f"{tanim} | alt düzey: {alt}, yalnız {etiket} | anlamlı {yon}ın içinde nerede yoğunlaştığı",
            ))
    return adimlar


def _duzey_adimi(conn, d: str, kosul: str, sinirlar: list[str], adlar: list[str], birim: str,
                 gunler: list[int], metrik: str, amac: str) -> QueryStep:
    anahtar = DUZEY_KOLONLARI[d]
    yy = ",\n       ".join(
        f"SUM(CASE WHEN acilis_zamani >= '{a}' AND acilis_zamani < '{b}' THEN {birim} ELSE 0 END) AS {ad}"
        for a, b, ad in zip(sinirlar, sinirlar[1:], adlar))
    on = ", ".join(anahtar + [""])
    sql = (f"SELECT {on}{', '.join(adlar)}, {adlar[2]} - {adlar[0]} AS yillik_fark,\n"
           f"       ROUND(100.0 * ({adlar[2]} - {adlar[0]}) / NULLIF({adlar[0]}, 0), 1) AS yillik_degisim_yuzde\n"
           f"FROM (\n  SELECT {on}{yy}\n  FROM v_is_emirleri\n  WHERE {kosul}"
           + (f"\n  GROUP BY {', '.join(anahtar)}" if anahtar else "")
           + f"\n)\nORDER BY yillik_fark DESC{', ' + ', '.join(anahtar) if anahtar else ''}")
    adim = sorgu(conn, sql, amac)
    if not adim.hata:
        _test_ekle(adim, len(anahtar), gunler, metrik)
    return adim


def _test_ekle(adim: QueryStep, ilk: int, gunler: list[int], metrik: str) -> None:
    """Satırlara gün ağırlıklı oran ve (sayım metriğinde) artış/azalış testinin p ve BH q değerlerini ekler."""
    taban_gun, son_gun, p_son = gunler[0] + gunler[1], gunler[2], gunler[2] / sum(gunler)
    ekler, p_ust, p_alt = [], [], []
    for satir in adim.satirlar:
        d1, d2, d3 = (int(satir[ilk + i] or 0) for i in range(3))
        beklenen = (d1 + d2) * son_gun / taban_gun
        ekler.append([round(beklenen, 1), round(d3 / beklenen, 2) if beklenen else None])
        if metrik == "ariza_sayisi":
            p_ust.append(binom_ust_kuyruk(d3, d1 + d2 + d3, p_son))
            p_alt.append(1.0 - binom_ust_kuyruk(d3 + 1, d1 + d2 + d3, p_son))
    adim.kolonlar += ["taban_hizinda_beklenen", "oran"]
    if p_ust:
        adim.kolonlar += ["p_artis", "q_artis", "p_azalis", "q_azalis", "yorum"]
        for e, pu, qu, pa, qa in zip(ekler, p_ust, bh(p_ust), p_alt, bh(p_alt)):
            yorum = "anlamlı artış" if qu < ANLAMLILIK else "anlamlı azalış" if qa < ANLAMLILIK else None
            e += [_p(pu), _p(qu), _p(pa), _p(qa), f"{yorum} (q<0,05)" if yorum else "belirgin değişim yok"]
    adim.satirlar = [s + e for s, e in zip(adim.satirlar, ekler)]


def odak_adaylari(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    """Ekipman grubunda odak adaylarının ham olguları: son 12 ay duruş ve arıza sayısı, son 6 ay ile önceki 6 ay duruşu,
    kritiklik harfi ve parça maliyeti. Ağırlıklı skor yok; sıralama son 12 ay duruşa göre, seçimi agent yapar."""
    filtreler = filtreleri_dogrula(conn, argumanlar.get("filtreler"), EKIPMAN_FILTRELERI)
    n = tamsayi("n", argumanlar.get("n"), 1, 50, 10)
    meta = meta_oku(conn)
    son12, son6 = ay_kaydir(meta.ref, -11), ay_kaydir(meta.ref, -5)
    e_kosul = " AND ".join(filtre_kosullari(filtreler)) or "1 = 1"
    sql = f"""\
WITH e AS (
  SELECT ekipman_id, ekipman_adi, tesis, hat, kritiklik FROM v_ekipman WHERE {e_kosul}
),
d AS (
  SELECT ekipman_id,
         SUM(CASE WHEN acilis_zamani >= '{son12}' THEN 1 ELSE 0 END) AS son12_ariza_sayisi,
         SUM(CASE WHEN acilis_zamani >= '{son12}' THEN durus_suresi_dk ELSE 0 END) AS son12_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '{son6}' THEN durus_suresi_dk ELSE 0 END) AS son6_durus_dk,
         SUM(CASE WHEN acilis_zamani >= '{son12}' AND acilis_zamani < '{son6}' THEN durus_suresi_dk ELSE 0 END) AS onceki6_durus_dk
  FROM v_is_emirleri
  WHERE is_emri_tipi = 'Arıza' AND ekipman_id IN (SELECT ekipman_id FROM e)
  GROUP BY ekipman_id
),
p AS (
  SELECT ekipman_id, SUM(tutar_tl) AS son12_parca_tl
  FROM v_parca_kullanim
  WHERE acilis_zamani >= '{son12}' AND ekipman_id IN (SELECT ekipman_id FROM e)
  GROUP BY ekipman_id
),
b AS (
  SELECT e.ekipman_id, e.ekipman_adi, e.tesis, e.hat, e.kritiklik,
         COALESCE(d.son12_ariza_sayisi, 0) AS son12_ariza_sayisi,
         COALESCE(d.son12_durus_dk, 0) AS son12_durus_dk,
         COALESCE(d.son6_durus_dk, 0) AS son6_durus_dk,
         COALESCE(d.onceki6_durus_dk, 0) AS onceki6_durus_dk,
         COALESCE(p.son12_parca_tl, 0) AS son12_parca_tl
  FROM e
  LEFT JOIN d USING (ekipman_id)
  LEFT JOIN p USING (ekipman_id)
),
s AS (
  SELECT b.*,
         ROW_NUMBER() OVER (ORDER BY son12_durus_dk DESC, ekipman_id) AS durus_sirasi,
         ROW_NUMBER() OVER (ORDER BY son6_durus_dk - onceki6_durus_dk DESC, ekipman_id) AS artis_sirasi
  FROM b
)
SELECT ekipman_id, ekipman_adi, tesis, hat, kritiklik, son12_ariza_sayisi, son12_durus_dk,
       ROUND(100.0 * son12_durus_dk / NULLIF((SELECT SUM(son12_durus_dk) FROM b), 0), 1) AS durus_payi_yuzde,
       son6_durus_dk, onceki6_durus_dk, son6_durus_dk - onceki6_durus_dk AS durus_degisim_dk,
       ROUND(1.0 * son6_durus_dk / NULLIF(onceki6_durus_dk, 0), 2) AS durus_degisim_kati,
       ROUND(son12_parca_tl, 2) AS son12_parca_tl, durus_sirasi, artis_sirasi
FROM s
WHERE durus_sirasi <= {n} OR artis_sirasi <= {n}
ORDER BY durus_sirasi"""
    aciklama = (
        f"odak_adaylari: grup = {filtre_metni(filtreler)} | ham olgular, ağırlıklı skor yok; seçim ve seçim kuralı senin | "
        f"son 12 ay = {son12} sonrası, son 6 ay = {son6} sonrası, önceki 6 ay = {son12} – {son6} | yalnız arıza iş emirleri | "
        f"durus_payi_yuzde = ekipmanın son 12 ay duruşunun gruptaki toplama oranı | durus_degisim_kati = son 6 ay / önceki "
        f"6 ay (önceki 0 ise boş) | durus_sirasi: son 12 ay duruşa göre sıra, artis_sirasi: son 6 ay − önceki 6 ay farkına "
        f"göre sıra | her iki sıralamada ilk {n} listelenir"
    )
    return [sorgu(conn, sql, aciklama)]


def stok_durumu(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    """Güncel stoğun son 6 ayın ortalama günlük tüketimiyle kaç gün yeteceği; `ufuk_gun` verilirse yeter/yetmez.
    Tüketimin aynı hızla sürdüğü varsayılır; temin süresi ve minimum stok verisi yoktur."""
    malzemeler = argumanlar.get("malzemeler") or []
    filtre = filtreleri_dogrula(conn, {"malzeme": malzemeler} if malzemeler else {}, ["malzeme"])
    ufuk = tamsayi("ufuk_gun", argumanlar.get("ufuk_gun"), 1, 730, None)
    meta = meta_oku(conn)
    son6 = ay_kaydir(meta.ref, -5)
    gun = (date.fromisoformat(meta.ref) - date.fromisoformat(son6)).days + 1
    ek = ""
    if ufuk:
        ek = (f",\n       {ufuk} AS ufuk_gun, ROUND(SUM(p.adet) * {ufuk} / {gun}.0, 1) AS ufuk_ihtiyac,\n"
              f"       CASE WHEN m.stok_adedi * {gun}.0 / SUM(p.adet) >= {ufuk} THEN 'yeter' ELSE 'yetmez' END AS ufka_yeterli")
    kosul = f"p.acilis_zamani >= '{son6}'"
    if filtre:
        kosul += f" AND p.malzeme_adi IN ({', '.join(tirnak(v) for v in filtre['malzeme'])})"
    sql = f"""\
SELECT p.malzeme_kodu, p.malzeme_adi, m.stok_adedi,
       SUM(p.adet) AS son6ay_kullanim,
       ROUND(1.0 * m.stok_adedi / SUM(p.adet), 6) AS stok_orani,
       ROUND(m.stok_adedi * {gun}.0 / SUM(p.adet), 1) AS stok_yeterlilik_gun{ek}
FROM v_parca_kullanim p
JOIN malzemeler m ON m.malzeme_kodu = p.malzeme_kodu
WHERE {kosul}
GROUP BY p.malzeme_kodu, p.malzeme_adi, m.stok_adedi
ORDER BY stok_orani, p.malzeme_kodu"""
    aciklama = (f"stok_durumu: güncel stok / son 6 ay ({son6} – {meta.ref}, {gun} gün) tüketim hızı | "
                f"malzeme: {', '.join(filtre.get('malzeme', [])) or 'tümü'}"
                + (f" | ufuk: {ufuk} gün" if ufuk else "")
                + " | varsayım: tüketim son 6 aydaki hızla sürer; temin süresi, minimum stok ve stok geçmişi verisi yok, "
                  "bu yüzden sonuç kaba bir göstergedir | son 6 ayda kullanılmayan malzeme listede yer almaz")
    return [sorgu(conn, sql, aciklama)]
