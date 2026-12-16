"""Modelin çağırabildiği araçların şemaları ve `ad → fonksiyon` dağıtım sözlüğü."""

import json
import re
import sqlite3
from collections.abc import Callable
from typing import Any

from bakim import semantik
from bakim.contracts import QueryStep
from bakim.guard import SorguReddedildi, calistir

MODELE_DONEN_MAX_SATIR = 100
ADIMDA_SAKLANAN_MAX_SATIR = 500
MODELE_HUCRE_MAX_KARAKTER = 500
MODELE_OZET_MAX_KARAKTER = 20_000
KISALTMA = " … [kısaltıldı]"

SONUC_DURUMLARI = ["cevaplandi", "veri_yok", "kapsam_disi", "engellendi", "netlestirme_gerekli"]

SQL_CALISTIR = {
    "type": "function",
    "function": {
        "name": "sql_calistir",
        "description": (
            "Yedek yol: diğer veri araçlarının karşılamadığı sorular için tek bir salt-okunur SQLite SELECT/WITH "
            "sorgusu çalıştırır. Yalnızca izinli view ve referans tabloları kullanılabilir. Hata olursa hata mesajı döner."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {"type": "string", "description": "Çalıştırılacak SQLite SELECT veya WITH sorgusu."},
                "amac": {"type": "string", "description": "Sorgunun neyi bulduğu ve neden bir veri aracı yetmediği (kısa, Türkçe)."},
            },
            "required": ["sql", "amac"],
        },
    },
}

_FILTRE_SEMASI = {
    "type": "object",
    "description": (
        "Filtre adı → değer listesi, ör. {\"tesis\": [\"Sıcak Haddehane\"], \"ariza_kodu\": [\"M01\"]}. "
        "Değerler veride birebir olmalı; emin değilsen önce varlik_bul."
    ),
    "properties": {ad: {"type": "array", "items": {"type": "string"}} for ad in semantik.FILTRELER},
}


def _arac(ad: str, aciklama: str, ozellikler: dict, zorunlu: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": ad,
            "description": aciklama,
            "parameters": {"type": "object", "properties": ozellikler, **({"required": zorunlu} if zorunlu else {})},
        },
    }


METRIK_HESAPLA = _arac(
    "metrik_hesapla",
    "Tanımlı bir bakım metriğini kırılım, filtre ve dönemle hesaplar; sıralama ve ilk N. Tek metrik, sayım, toplam, "
    "ortalama, en çok/en az soruları için ilk tercih. Örnek: {\"metrik\": \"durus\", \"kirilim\": [\"ekipman\"], "
    "\"filtreler\": {\"tesis\": [\"Sıcak Haddehane\"]}, \"donem\": \"2025\", \"ilk_n\": 5}",
    {
        "metrik": {
            "type": "string",
            "enum": list(semantik.METRIKLER),
            "description": (
                "durus = toplam hat duruşu (dk); mttr = kapalı arızalarda açılış→kapanış ortalaması, bekleme/onarım ayrımıyla; "
                "mtbf = dönem süresi / arıza sayısı; ort_bekleme = müdahaleye başlama süresi; tekrar = aynı ekipmanda aynı "
                "kodun tekrarı; planli_pay = planlı bakım iş emri payı (%); parca_maliyeti güncel birim fiyatla TL."
            ),
        },
        "kirilim": {"type": "array", "items": {"type": "string", "enum": semantik.KIRILIMLAR},
                    "description": "En fazla 2 kırılım (GROUP BY), ör. [\"tesis\", \"ceyrek\"]. Boş: tek toplam."},
        "filtreler": _FILTRE_SEMASI,
        "donem": {"type": "string", "description": (
            "Hazır ad: tum_veri (varsayılan), 2025, 2026-H1, 2026-Q2, 2026-05, son_3_ay, son_6_ay, onceki_6_ay, son_12_ay; "
            "ya da 'YYYY-MM-DD/YYYY-MM-DD' (bitiş dahil).")},
        "ilk_n": {"type": "integer", "description": "Yalnızca ilk N satır (1–100)."},
        "siralama": {"type": "string", "enum": ["azalan", "artan"], "description": "Metriğe göre sıralama yönü."},
        "tahminli_kod": {"type": "boolean", "description": "Boş arıza kodlarını tahminle doldurulmuş kodla say."},
    },
    ["metrik"],
)

ARTIS_TESTI = _arac(
    "artis_testi",
    "Arıza sayısında ya da duruşta son 3 yarıyılı gün ağırlıklı karşılaştırır; arıza sayısında binom testi ve "
    "Benjamini-Hochberg ile anlamlı artış/azalışı işaretler, çeyreklik seriyi de döner. 'Artıyor mu, nerede "
    "yoğunlaşıyor' soruları için. Cevapta anlamlı değişen grupları da, belirgin değişim olmayanları da adıyla yaz. "
    "Hiçbir grup tek başına anlamlı değilse en çok değişen 2-3 grubu adı ve rakamıyla yaz. "
    "Örnek: {\"metrik\": \"ariza_sayisi\", \"filtreler\": {\"ariza_kodu\": [\"M01\"]}, \"duzey\": \"tesis\"}",
    {
        "metrik": {"type": "string", "enum": ["ariza_sayisi", "durus"]},
        "filtreler": _FILTRE_SEMASI,
        "duzey": {"type": "string", "enum": ["genel", "tesis", "hat", "ekipman"],
                  "description": "Karşılaştırma düzeyi; genel toplam her zaman ayrıca döner. Anlamlı artış ya da azalış çıkan en fazla 2 grup bir alt düzeyde (tesis → hat, hat → ekipman) ayrıca test edilir."},
    },
)

ODAK_ADAYLARI = _arac(
    "odak_adaylari",
    "'Hangi ekipmana odaklanmalıyız' sorusu için ekipman başına ham olguları verir, skor hesaplamaz: son 12 ay duruş, "
    "duruş payı ve arıza sayısı, son 6 ay ile önceki 6 ay duruşu ve değişimi, kritiklik harfi, son 12 ay parça maliyeti; "
    "duruşa göre ve artışa göre sıraları. Seçimi sen yap, uyguladığın kuralı yaz; kendi ağırlığını uydurma. Ardından "
    "seçtiğin adaylarda duruşu hangi arıza kodlarının sürüklediğine ve arıza sayısındaki artışın anlamlı olup olmadığına "
    "bak. Örnek: {\"filtreler\": {\"tesis\": [\"Sıcak Haddehane\"]}}",
    {
        "filtreler": {**_FILTRE_SEMASI, "properties": {
            ad: _FILTRE_SEMASI["properties"][ad] for ad in ("tesis", "hat", "ekipman_tipi", "kritiklik")}},
        "n": {"type": "integer", "description": "Duruş sırasında ve artış sırasında ilk kaç ekipman listelensin (1–50, varsayılan 10)."},
    },
)

STOK_DURUMU = _arac(
    "stok_durumu",
    "Güncel stoğun son 6 ayın ortalama günlük tüketimiyle kaç gün yeteceğini hesaplar; ufuk_gun verilirse yeter/yetmez. "
    "Tüketimin aynı hızla sürdüğünü varsayar; temin süresi ve minimum stok verisi yok, bunu cevapta varsayım olarak yaz. "
    "Örnek: {\"malzemeler\": [\"Rulman 6312-2RS\", \"Rulman 22320 E\"], \"ufuk_gun\": 92}",
    {
        "malzemeler": {"type": "array", "items": {"type": "string"}, "description": "Malzeme adı ya da kodu; boş: tümü."},
        "ufuk_gun": {"type": "integer", "description": "Yetip yetmeyeceği sorulan gün sayısı, ör. bir çeyrek için 92."},
    },
)

VARLIK_BUL = _arac(
    "varlik_bul",
    "Kullanıcının yazdığı adı (yazım hatalı ya da ekli olabilir) veride birebir geçen değere eşler; en iyi 3 adayı "
    "farklarıyla (eşleşmeyen kelime, harf farkı, fazla kelime) döner, seçim senin. metin boşsa türün bütün değerlerini listeler. Sayıları düzeltmez. "
    "Örnek: {\"metin\": \"finis hadde reduktor 4\", \"tur\": \"ekipman\"}",
    {
        "metin": {"type": "string", "description": "Aranacak ad."},
        "tur": {"type": "string", "enum": list(semantik.FILTRELER), "description": "Aranacak tür (isteğe bağlı)."},
    },
)

SONUC_VER = {
    "type": "function",
    "function": {
        "name": "sonuc_ver",
        "description": "Nihai cevabı bildirir ve görevi bitirir. Her soru bu araçla bitmelidir.",
        "parameters": {
            "type": "object",
            "properties": {
                "cevap": {
                    "type": "string",
                    "description": "Kullanıcıya gösterilecek Türkçe cevap. Sayılar sorgu sonuçlarından birebir alınmalı.",
                },
                "durum": {"type": "string", "enum": SONUC_DURUMLARI, "description": "Cevabın durumu."},
                "varsayimlar": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Kullanılan tanımlar ve varsayımlar; yoksa boş liste.",
                },
                "tablo_sorgu_no": {
                    "type": "integer",
                    "description": "Ana sonuç tablosu olarak gösterilecek sorgunun numarası (veri aracı sonucundaki 'sorgu_no'). Yoksa 0.",
                },
                "tablo_basligi": {"type": "string", "description": "Ana tablonun başlığı. Tablo yoksa boş."},
                "soru_parcalari": {
                    "type": "array",
                    "description": (
                        "Sorunun ayrı ayrı istediği her parça (ör. 'artıyor mu', 'nerede yoğunlaşıyor', 'genel mi', "
                        "'hangisi daha sorunlu', 'önceliği nereye vermeli'). Her parça için cevap metninde açıkça "
                        "karşılandı mı? Karşılanmayan parça varsa önce cevabı tamamla."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {"parca": {"type": "string"}, "karsilandi": {"type": "boolean"}},
                        "required": ["parca", "karsilandi"],
                    },
                },
            },
            "required": ["cevap", "durum", "varsayimlar", "soru_parcalari"],
        },
    },
}

TUM_ARACLAR = [METRIK_HESAPLA, ARTIS_TESTI, ODAK_ADAYLARI, STOK_DURUMU, VARLIK_BUL, SQL_CALISTIR, SONUC_VER]


ARIZA_KOLONLARI = ("ariza_kodu", "durus_suresi_dk", "cozum_dk", "bekleme_dk", "onarim_dk")
TIP_FILTRESI_HATASI = (
    "İş emri tipi filtresi yok: v_is_emirleri'nde arıza kodu, duruş ya da süre kolonu kullanan sorgu is_emri_tipi'ni "
    "açıkça filtrelemeli. Arıza analizi için WHERE is_emri_tipi = 'Arıza' ekle; bilerek tüm tipleri istiyorsan "
    "is_emri_tipi IN (...) ile açıkça yaz."
)


def tip_filtresi_eksik(sql: str) -> bool:
    """v_is_emirleri'nde arızaya özgü kolon kullanıp is_emri_tipi'ne hiç değinmeyen sorguyu yakalar."""
    kucuk = sql.lower()
    return "v_is_emirleri" in kucuk and "is_emri_tipi" not in kucuk and any(k in kucuk for k in ARIZA_KOLONLARI)


def sql_calistir(conn: sqlite3.Connection, argumanlar: dict) -> list[QueryStep]:
    sql, amac = str(argumanlar.get("sql") or ""), str(argumanlar.get("amac") or "")
    if tip_filtresi_eksik(sql):
        return [QueryStep(amac=amac, sql=sql, hata=TIP_FILTRESI_HATASI)]
    return [sorgu_calistir(conn, sql, amac)]


VERI_ARACLARI: dict[str, Callable[[sqlite3.Connection, dict], list[QueryStep]]] = {
    **semantik.ARACLAR,
    "sql_calistir": sql_calistir,
}
ARAC_SORGU_SAYISI = {"artis_testi": 5}


def arguman_coz(ham: str | dict | None) -> dict[str, Any]:
    """Araç argümanlarını sözlüğe çevirir; bozuk JSON'da ValueError fırlatır."""
    if isinstance(ham, dict):
        return ham
    if not ham:
        return {}
    try:
        deger = json.loads(ham)
    except json.JSONDecodeError:
        kod_blogu = re.search(r"\{.*\}", ham, re.DOTALL)
        if not kod_blogu:
            raise ValueError("Araç argümanları geçerli JSON değil.")
        deger = json.loads(kod_blogu.group(0))
    if not isinstance(deger, dict):
        raise ValueError("Araç argümanları bir JSON nesnesi olmalı.")
    return deger


def _hucre(deger: Any) -> Any:
    if isinstance(deger, float):
        return round(deger, 4)
    if isinstance(deger, bytes):
        return "<ikili veri>"
    return deger


def sorgu_calistir(conn: sqlite3.Connection, sql: str, amac: str) -> QueryStep:
    """SQL'i guard üzerinden çalıştırır ve sonucu (veya hatayı) QueryStep olarak döner."""
    try:
        sonuc = calistir(conn, sql, max_satir=ADIMDA_SAKLANAN_MAX_SATIR)
    except SorguReddedildi as hata:
        return QueryStep(amac=amac, sql=sql, hata=str(hata))
    return QueryStep(
        amac=amac,
        sql=sonuc.sql,
        kolonlar=sonuc.kolonlar,
        satirlar=[[_hucre(h) for h in satir] for satir in sonuc.satirlar],
        satir_sayisi=sonuc.toplam_satir,
        sure_ms=sonuc.sure_ms,
    )


def _modele_hucre(deger: Any) -> Any:
    if isinstance(deger, str) and len(deger) > MODELE_HUCRE_MAX_KARAKTER:
        return deger[:MODELE_HUCRE_MAX_KARAKTER] + KISALTMA
    return deger


def modele_ozet(adim: QueryStep, sorgu_no: int, aciklama: str = "") -> str:
    """Bir sorgu adımını modele dönecek kısa JSON metnine çevirir; çıktı `MODELE_OZET_MAX_KARAKTER` ile sınırlı."""
    if adim.hata:
        ipucu = "Sorguyu düzeltip tekrar dene." if adim.sql else "Parametreyi izinli değerlerle düzeltip tekrar çağır."
        return json.dumps({"sorgu_no": sorgu_no, "hata": adim.hata, "ipucu": ipucu}, ensure_ascii=False)
    satirlar = [[_modele_hucre(h) for h in satir] for satir in adim.satirlar[:MODELE_DONEN_MAX_SATIR]]
    yanit: dict[str, Any] = {
        "sorgu_no": sorgu_no,
        **({"aciklama": aciklama} if aciklama else {}),
        "kolonlar": adim.kolonlar,
        "satirlar": satirlar,
        "satir_sayisi": adim.satir_sayisi,
    }
    if adim.satir_sayisi > len(satirlar):
        yanit["not"] = (
            f"Yalnızca ilk {len(satirlar)} satır gösterildi. Gerekirse sorguyu GROUP BY/ORDER BY/LIMIT ile daralt."
        )
    elif adim.satir_sayisi >= ADIMDA_SAKLANAN_MAX_SATIR:
        yanit["not"] = f"Sonuç {ADIMDA_SAKLANAN_MAX_SATIR} satırla sınırlandı."
    if adim.satir_sayisi == 0:
        yanit["not"] = "Sorgu hiç satır döndürmedi; filtre değerlerinin yazımını kontrol et."
    metin = json.dumps(yanit, ensure_ascii=False, default=str)
    while len(metin) > MODELE_OZET_MAX_KARAKTER and yanit["satirlar"]:
        yanit["satirlar"] = yanit["satirlar"][: len(yanit["satirlar"]) // 2]
        yanit["not"] = (
            f"Sonuç çok uzun olduğu için yalnızca ilk {len(yanit['satirlar'])} satır gösterildi. "
            "Sorguyu daha az kolon ve satır dönecek şekilde daralt."
        )
        metin = json.dumps(yanit, ensure_ascii=False, default=str)
    return metin[:MODELE_OZET_MAX_KARAKTER]
