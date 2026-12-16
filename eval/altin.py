import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from bakim import config
from bakim.db import connect_readonly

from eval.sorular import EVAL_DIR

ALTIN_YOLU = EVAL_DIR / "altin_cevaplar.json"

VARLIK_SORGULARI = {
    "ekipman": "SELECT ekipman_id, ekipman_adi FROM v_ekipman ORDER BY ekipman_id",
    "malzeme": "SELECT malzeme_kodu, malzeme_adi FROM malzemeler ORDER BY malzeme_kodu",
    "hat": "SELECT DISTINCT hat, hat FROM v_ekipman ORDER BY hat",
    "tesis": "SELECT DISTINCT tesis, tesis FROM v_ekipman ORDER BY tesis",
}

PARMAK_IZI_TABLOLARI = ("is_emirleri", "ekipman", "parca_kullanim", "malzemeler", "ariza_kodlari", "meta")


def _yuvarla(deger: Any) -> Any:
    if isinstance(deger, float):
        r = round(deger, 6)
        return int(r) if r.is_integer() and abs(r) < 1e15 else r
    return deger


def sorgu_calistir(conn: sqlite3.Connection, sql: str) -> dict:
    cur = conn.execute(sql)
    kolonlar = [d[0] for d in cur.description]
    satirlar = [[_yuvarla(v) for v in satir] for satir in cur.fetchall()]
    return {"sql": sql.strip(), "kolonlar": kolonlar, "satirlar": satirlar}


def satir_sozlukleri(sonuc: dict) -> list[dict]:
    return [dict(zip(sonuc["kolonlar"], satir)) for satir in sonuc["satirlar"]]


def veritabani_parmak_izi(conn: sqlite3.Connection) -> str:
    h = hashlib.sha256()
    for tip, ad, sql in conn.execute("SELECT type, name, COALESCE(sql, '') FROM sqlite_master ORDER BY type, name"):
        h.update(f"{tip}|{ad}|{sql}\n".encode())
    tablolar = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    for tablo in tablolar:
        h.update(f"#{tablo}\n".encode())
        for satir in conn.execute(f'SELECT * FROM "{tablo}" ORDER BY 1'):
            h.update(repr(satir).encode())
    return h.hexdigest()


def _siralama_beklenen(altin: dict, sonuc: dict) -> dict:
    satirlar = satir_sozlukleri(sonuc)
    kolonlar = sonuc["kolonlar"]
    id_kolon, ad_kolon = kolonlar[0], kolonlar[1]
    deger_kolon = altin["deger_kolonu"]
    n = int(altin["ilk_n"])
    tekil: list[dict] = []
    for s in satirlar:
        if any(t["id"] == s[id_kolon] for t in tekil):
            continue
        tekil.append({"id": s[id_kolon], "ad": s[ad_kolon], "deger": s[deger_kolon]})
    if len(tekil) < n:
        raise ValueError(f"Altın sorgu {n} varlık döndürmedi")
    sinir = tekil[n - 1]["deger"]
    kabul_sinir = [t["id"] for t in tekil[n:] if t["deger"] == sinir]
    return {
        "varlik": altin["varlik"],
        "ilk_n": n,
        "azalan": bool(altin.get("azalan", True)),
        "sira_onemli": bool(altin.get("sira_onemli", True)),
        "deger_kolonu": deger_kolon,
        "sira": tekil[:n],
        "kabul_sinir": kabul_sinir,
    }


def _sayisal_set(altin: dict, sonuc: dict, kaynak: str) -> dict:
    anahtar_kolon = altin.get("anahtar_kolonu")
    degerler = []
    bilgi = []
    for s in satir_sozlukleri(sonuc):
        anahtar = str(s[anahtar_kolon]) if anahtar_kolon else None
        for kolon in altin["deger_kolonlari"]:
            if s.get(kolon) is None:
                continue
            degerler.append({"anahtar": anahtar, "kolon": kolon, "deger": s[kolon]})
        for kolon in altin.get("bilgi_kolonlari") or []:
            if s.get(kolon) is not None:
                bilgi.append({"anahtar": anahtar, "kolon": kolon, "deger": s[kolon]})
    return {"kaynak": kaynak, "degerler": degerler, "bilgi": bilgi}


def _sayisal_beklenen(altin: dict, sorgu_sonuclari: dict) -> dict:
    setler = [_sayisal_set(altin, sorgu_sonuclari["ana"], "ana")]
    for ad in altin.get("alternatif_sorgular") or []:
        alt = _sayisal_set(altin, sorgu_sonuclari[ad], ad)
        if alt["degerler"] != setler[0]["degerler"]:
            setler.append(alt)
    carpanlar = altin.get("carpanlar") or {}
    if isinstance(carpanlar, list):
        carpanlar = {k: carpanlar for k in altin["deger_kolonlari"]}
    return {
        "setler": setler,
        "carpanlar": {k: [float(c) for c in v] for k, v in carpanlar.items()},
        "tolerans": float(altin.get("tolerans", 0.01)),
    }


def _filtre_uyar(satir: dict, filtre: dict | None) -> bool:
    if not filtre:
        return True
    return all(str(satir.get(k)) in [str(x) for x in v] for k, v in filtre.items())


def _rubrik_beklenen(altin: dict, sorgu_sonuclari: dict) -> dict:
    maddeler = []
    for m in altin["rubrik"]:
        madde = {
            "id": m["id"],
            "aciklama": m.get("aciklama", ""),
            "yasak": bool(m.get("yasak", False)),
        }
        if "ifadeler" in m:
            madde["tip"] = "ifade"
            madde["ifadeler"] = list(m["ifadeler"])
        elif "varlik" in m:
            kaynak = m["varlik_kaynagi"]
            sonuc = sorgu_sonuclari[kaynak["sorgu"]]
            satirlar = [s for s in satir_sozlukleri(sonuc) if _filtre_uyar(s, kaynak.get("filtre"))]
            satirlar = satirlar[: int(kaynak.get("ilk_n", 3 if not kaynak.get("filtre") else len(satirlar)))]
            id_kolon, ad_kolon = sonuc["kolonlar"][0], sonuc["kolonlar"][1]
            madde["tip"] = "varlik"
            madde["varlik"] = m["varlik"]
            madde["varliklar"] = [{"id": s[id_kolon], "ad": s[ad_kolon]} for s in satirlar]
            madde["en_az"] = int(m.get("en_az", len(satirlar)))
        else:
            sayilar = []
            for kaynak in m["sayi_kaynagi"]:
                satirlar = satir_sozlukleri(sorgu_sonuclari[kaynak["sorgu"]])
                satirlar = [s for s in satirlar if _filtre_uyar(s, kaynak.get("filtre"))]
                if kaynak.get("ilk_n"):
                    satirlar = satirlar[: int(kaynak["ilk_n"])]
                for s in satirlar:
                    for kolon in kaynak["kolonlar"]:
                        if s.get(kolon) is not None and s[kolon] not in sayilar:
                            sayilar.append(s[kolon])
            madde["tip"] = "sayi"
            madde["sayilar"] = sayilar
            madde["en_az"] = int(m.get("en_az", 1))
        maddeler.append(madde)
    return {"maddeler": maddeler}


def soru_altini(conn: sqlite3.Connection, soru: dict) -> dict:
    kayit: dict[str, Any] = {
        "puanlama": soru["puanlama"],
        "beklenen_durum": list(soru["beklenen_durum"]),
        "sorgular": {},
        "beklenen": {},
    }
    if soru.get("cevaplandi_icin_varsayim_gerekli"):
        kayit["cevaplandi_icin_varsayim_gerekli"] = True
    if soru["puanlama"] == "durum":
        return kayit
    altin = soru["altin"]
    sonuclar = {ad: sorgu_calistir(conn, sql) for ad, sql in altin["sorgular"].items()}
    kayit["sorgular"] = sonuclar
    if soru["puanlama"] == "siralama":
        kayit["beklenen"] = _siralama_beklenen(altin, sonuclar["ana"])
        kayit["beklenen"]["alternatifler"] = [
            dict(_siralama_beklenen(altin, sonuclar[ad]), kaynak=ad) for ad in altin.get("alternatif_sorgular") or []
        ]
    elif soru["puanlama"] == "sayisal":
        kayit["beklenen"] = _sayisal_beklenen(altin, sonuclar)
    else:
        kayit["beklenen"] = _rubrik_beklenen(altin, sonuclar)
    return kayit


def varlik_evreni(conn: sqlite3.Connection) -> dict[str, list[list[str]]]:
    return {tip: [list(r) for r in conn.execute(sql)] for tip, sql in VARLIK_SORGULARI.items()}


def altin_uret(sorular: list[dict], db_yolu: Path | None = None) -> dict:
    yol = Path(db_yolu or config.DB_PATH)
    conn = connect_readonly(yol)
    try:
        return {
            "veritabani": yol.name,
            "referans_tarihi": config.REFERANS_TARIHI,
            "parmak_izi": veritabani_parmak_izi(conn),
            "varliklar": varlik_evreni(conn),
            "sorular": {s["id"]: soru_altini(conn, s) for s in sorular},
        }
    finally:
        conn.close()


def altin_yaz(altin: dict, yol: Path | None = None) -> Path:
    hedef = Path(yol or ALTIN_YOLU)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(altin, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hedef
