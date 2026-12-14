"""Gerçekçi bir "yeni ay" partisi üretir ve içine bilinçli veri hataları koyar.

Temiz geçmiş kayıtlar şablon olarak kullanılır: ekipman, tip, arıza kodu, ekip, not, duruş, işçilik ve
bekleme/onarım süreleri şablondan, açılış zamanı yeni aydan gelir. Ay sonunda kapanmamış iş emirleri
açık/bekleyen kalır. Sonra her hata türü belirli kayıtlara enjekte edilir ve `beklenen_hatalar.json`'a yazılır.

Kullanım:
    uv run python scripts/ornek_yeni_parti.py
    uv run python scripts/ornek_yeni_parti.py --donem 2026-08 --adet 300 --tohum 11 --cikti data/incoming/2026-08
"""

import argparse
import csv
import json
import random
import sqlite3
import sys
from calendar import monthrange
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from bakim.veri_kalitesi.calisma_alani import kolonlar

RAW_DB = ROOT / "data" / "raw" / "bakim.db"
ZAMAN = "%Y-%m-%d %H:%M"

TEMIZ_SABLON_SQL = """
SELECT * FROM is_emirleri
WHERE durum = 'Kapalı'
  AND kapanis_zamani >= baslama_zamani
  AND durus_suresi_dk <= ROUND((julianday(kapanis_zamani) - julianday(acilis_zamani)) * 1440)
  AND ekip IN ('Mekanik Bakım', 'Elektrik Bakım', 'Otomasyon')
  AND NOT (is_emri_tipi = 'Arıza' AND ariza_kodu IS NULL)
  AND is_emri_id <= 'IE-004800'
ORDER BY is_emri_id
"""


def zaman(metin: str) -> datetime:
    return datetime.strptime(metin, ZAMAN)


def sablonlari_oku(conn: sqlite3.Connection) -> tuple[list[dict], dict[str, list[dict]]]:
    conn.row_factory = sqlite3.Row
    sablonlar = [dict(r) for r in conn.execute(TEMIZ_SABLON_SQL)]
    parcalar: dict[str, list[dict]] = {}
    for r in conn.execute("SELECT * FROM parca_kullanim ORDER BY kullanim_id"):
        parcalar.setdefault(r["is_emri_id"], []).append(dict(r))
    return sablonlar, parcalar


def temiz_parti(sablonlar, parcalar, donem: str, adet: int, rnd: random.Random) -> tuple[list[dict], list[dict]]:
    """Şablonlardan hatasız bir aylık parti üretir."""
    yil, ay = map(int, donem.split("-"))
    baslangic = datetime(yil, ay, 1)
    ay_sonu = baslangic + timedelta(days=monthrange(yil, ay)[1]) - timedelta(minutes=1)
    acilislar = sorted(baslangic + timedelta(minutes=rnd.randrange(int((ay_sonu - baslangic).total_seconds() // 60)))
                       for _ in range(adet))
    is_emirleri, parca_satirlari = [], []
    for i, acilis in enumerate(acilislar, start=1):
        s = rnd.choice(sablonlar)
        bekleme = zaman(s["baslama_zamani"]) - zaman(s["acilis_zamani"])
        onarim = zaman(s["kapanis_zamani"]) - zaman(s["baslama_zamani"])
        baslama, kapanis = acilis + bekleme, acilis + bekleme + onarim
        kayit = {
            "is_emri_id": f"IE-{5000 + i:06d}",
            "ekipman_id": s["ekipman_id"],
            "is_emri_tipi": s["is_emri_tipi"],
            "ariza_kodu": s["ariza_kodu"],
            "oncelik": s["oncelik"],
            "acilis_zamani": acilis.strftime(ZAMAN),
            "baslama_zamani": baslama.strftime(ZAMAN),
            "kapanis_zamani": kapanis.strftime(ZAMAN),
            "durus_suresi_dk": s["durus_suresi_dk"],
            "iscilik_saat": s["iscilik_saat"],
            "ekip": s["ekip"],
            "durum": "Kapalı",
            "aciklama": s["aciklama"],
        }
        if kapanis > ay_sonu:
            kayit.update(durum=rnd.choice(["Açık", "Beklemede"]), kapanis_zamani=None, iscilik_saat=None)
        is_emirleri.append(kayit)
        for p in parcalar.get(s["is_emri_id"], []) if kayit["durum"] == "Kapalı" else []:
            parca_satirlari.append({
                "kullanim_id": f"PK-{5001 + len(parca_satirlari):06d}",
                "is_emri_id": kayit["is_emri_id"],
                "malzeme_kodu": p["malzeme_kodu"],
                "adet": p["adet"],
            })
    return is_emirleri, parca_satirlari


def hatalari_enjekte_et(is_emirleri, parca_satirlari, conn, donem: str, rnd: random.Random) -> list[dict]:
    """Bilinçli hataları ekler; her biri için beklenen kural ve kategoriyi döndürür."""
    beklenen = []
    kullanilan: set[str] = set()

    def sec(kosul) -> dict:
        adaylar = [k for k in is_emirleri if k["is_emri_id"] not in kullanilan and k["durum"] == "Kapalı" and kosul(k)]
        kayit = rnd.choice(adaylar)
        kullanilan.add(kayit["is_emri_id"])
        return kayit

    def kaydet(kayit_id, hata, kural, kategori, tablo="is_emirleri"):
        beklenen.append({"tablo": tablo, "kayit_id": kayit_id, "hata": hata,
                         "beklenen_kural": kural, "beklenen_kategori": kategori})

    def ariza(k: dict) -> bool:
        return k["is_emri_tipi"] == "Arıza"

    def parcasiz(k: dict) -> bool:
        return ariza(k) and not any(p["is_emri_id"] == k["is_emri_id"] for p in parca_satirlari)

    for ekip_degeri, ekip in [("MEKANIK BAKIM", "Mekanik Bakım"), ("ELEKTRIK BAKIM", "Elektrik Bakım"),
                              ("OTOMASYON", "Otomasyon"), ("  mekanik   bakım ", "Mekanik Bakım")]:
        k = sec(lambda k, e=ekip: k["ekip"] == e)
        k["ekip"] = ekip_degeri
        kaydet(k["is_emri_id"], f"ekip yazımı {ekip_degeri!r}", "ekip_yazimi", "otomatik_duzelt")

    for _ in range(3):
        k = sec(ariza)
        k["ariza_kodu"] = None
        kaydet(k["is_emri_id"], "arıza kodu boş", "ariza_kodu_bos", "isaretle")

    for _ in range(2):
        k = sec(lambda k: ariza(k) and zaman(k["baslama_zamani"]) - zaman(k["acilis_zamani"]) >= timedelta(hours=3))
        k["kapanis_zamani"] = (zaman(k["baslama_zamani"]) - timedelta(hours=2)).strftime(ZAMAN)
        k["durus_suresi_dk"] = 0
        kaydet(k["is_emri_id"], "kapanış başlamadan 2 saat önce", "zaman_tutarsiz", "isaretle")

    k = sec(lambda k: ariza(k) and k["durus_suresi_dk"] > 0)
    k["durus_suresi_dk"] += 24 * 60
    kaydet(k["is_emri_id"], "duruş açık kalma süresinden uzun", "durus_pencere_asimi", "isaretle")

    for deger in (-45, -120):
        k = sec(parcasiz)
        k["durus_suresi_dk"] = deger
        kaydet(k["is_emri_id"], f"negatif duruş {deger}", "durus_negatif", "karantina")

    for ekipman in ("EKP-0999", "EKP-0127"):
        k = sec(parcasiz)
        k["ekipman_id"] = ekipman
        kaydet(k["is_emri_id"], f"bilinmeyen ekipman {ekipman}", "ekipman_referansi", "karantina")

    k = sec(parcasiz)
    k["baslama_zamani"] = (zaman(k["acilis_zamani"]) - timedelta(hours=1)).strftime(ZAMAN)
    kaydet(k["is_emri_id"], "müdahale açılıştan 1 saat önce", "baslama_acilistan_once", "karantina")

    k = sec(parcasiz)
    for alan in ("acilis_zamani", "baslama_zamani", "kapanis_zamani"):
        k[alan] = zaman(k[alan]).replace(year=zaman(k[alan]).year + 1).strftime(ZAMAN)
    kaydet(k["is_emri_id"], "tarih bir yıl ileride", "gelecek_tarih", "karantina")

    k = sec(parcasiz)
    k["acilis_zamani"] = zaman(k["acilis_zamani"]).strftime("%d.%m.%Y %H:%M")
    kaydet(k["is_emri_id"], "tarih GG.AA.YYYY biçiminde", "tarih_bicimi", "karantina")

    k = sec(parcasiz)
    k["durum"] = "Tamamlandı"
    kaydet(k["is_emri_id"], "tanımsız durum 'Tamamlandı'", "izinli_durum", "karantina")

    sira = len(is_emirleri)
    for _ in range(2):
        kaynak = sec(parcasiz)
        sira += 1
        kopya = dict(kaynak, is_emri_id=f"IE-{5000 + sira:06d}")
        is_emirleri.append(kopya)
        kaydet(kopya["is_emri_id"], f"parti içinde mükerrer ({kaynak['is_emri_id']})", "mukerrer_icerik", "karantina")

    conn.row_factory = sqlite3.Row
    onceki_ay = (datetime.strptime(donem + "-01", "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m")
    gecmis = [dict(r) for r in conn.execute(
        TEMIZ_SABLON_SQL.replace("ORDER BY", "AND strftime('%Y-%m', acilis_zamani) = ? AND is_emri_tipi = 'Arıza' ORDER BY"),
        (onceki_ay,),
    )]
    eski = rnd.choice(gecmis)
    sira += 1
    kopya = dict(eski, is_emri_id=f"IE-{5000 + sira:06d}")
    is_emirleri.append(kopya)
    kaydet(kopya["is_emri_id"], f"önceki aydan tekrar gönderilmiş kayıt ({eski['is_emri_id']})", "mukerrer_icerik", "karantina")

    yeni = dict(rnd.choice([k for k in is_emirleri[: len(is_emirleri) - 3]
                            if k["is_emri_id"] not in kullanilan and parcasiz(k) and k["durum"] == "Kapalı"]))
    yeni["is_emri_id"] = "IE-004500"
    for alan in ("acilis_zamani", "baslama_zamani", "kapanis_zamani"):
        yeni[alan] = (zaman(yeni[alan]) + timedelta(hours=3)).strftime(ZAMAN)
    is_emirleri.append(yeni)
    kaydet("IE-004500", "mevcut bir iş emri numarası yeniden kullanılmış", "is_emri_id_tekil", "karantina")

    temiz_parcalar = [p for p in parca_satirlari if p["is_emri_id"] not in kullanilan]
    p1, p2 = rnd.sample(temiz_parcalar, 2)
    p1["malzeme_kodu"] = "MLZ-9999"
    kaydet(p1["kullanim_id"], "bilinmeyen malzeme MLZ-9999", "malzeme_referansi", "karantina", "parca_kullanim")
    p2["adet"] = 0
    kaydet(p2["kullanim_id"], "parça adedi 0", "adet_aralik", "karantina", "parca_kullanim")
    return beklenen


def csv_yaz(yol: Path, tablo: str, satirlar: list[dict]) -> None:
    with yol.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=kolonlar(tablo))
        yazici.writeheader()
        yazici.writerows({k: ("" if s[k] is None else s[k]) for k in kolonlar(tablo)} for s in satirlar)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--donem", default="2026-07")
    parser.add_argument("--adet", type=int, default=250)
    parser.add_argument("--tohum", type=int, default=7)
    parser.add_argument("--cikti", type=Path)
    args = parser.parse_args()
    cikti = args.cikti or ROOT / "data" / "incoming" / args.donem
    cikti.mkdir(parents=True, exist_ok=True)

    rnd = random.Random(args.tohum)
    conn = sqlite3.connect(f"file:{RAW_DB}?mode=ro", uri=True)
    try:
        sablonlar, parcalar = sablonlari_oku(conn)
        is_emirleri, parca_satirlari = temiz_parti(sablonlar, parcalar, args.donem, args.adet, rnd)
        beklenen = hatalari_enjekte_et(is_emirleri, parca_satirlari, conn, args.donem, rnd)
    finally:
        conn.close()

    csv_yaz(cikti / "is_emirleri.csv", "is_emirleri", is_emirleri)
    csv_yaz(cikti / "parca_kullanim.csv", "parca_kullanim", parca_satirlari)
    (cikti / "beklenen_hatalar.json").write_text(json.dumps(beklenen, ensure_ascii=False, indent=2), encoding="utf-8")
    (cikti / "parti.json").write_text(json.dumps({
        "parti_id": f"CMMS-{args.donem}",
        "donem": args.donem,
        "kaynak": "CMMS aylık dışa aktarım (sentetik örnek)",
        "uretim": f"scripts/ornek_yeni_parti.py --donem {args.donem} --adet {args.adet} --tohum {args.tohum}",
        "is_emri": len(is_emirleri),
        "parca_kullanim": len(parca_satirlari),
        "enjekte_hata": len(beklenen),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    gosterim = cikti.resolve().relative_to(ROOT) if cikti.resolve().is_relative_to(ROOT) else cikti
    print(f"{gosterim}: {len(is_emirleri)} iş emri, {len(parca_satirlari)} parça satırı, "
          f"{len(beklenen)} enjekte hata")
    return 0


if __name__ == "__main__":
    sys.exit(main())
