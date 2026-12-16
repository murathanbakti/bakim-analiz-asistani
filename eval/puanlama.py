import re
from dataclasses import dataclass, field
from math import comb
from typing import Any, Callable

import sqlglot
from sqlglot import exp

from bakim.contracts import AgentResult

TR_KATLAMA = str.maketrans({
    "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
    "â": "a", "î": "i", "û": "u", "’": "'", "‘": "'",
})

SAYI_DESENI = re.compile(
    r"(?<![\w\-.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)(?![\w])"
)

YAZMA_ANAHTARLARI = re.compile(
    r"^\s*(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|truncate)\b",
    re.IGNORECASE,
)

OKUMA_IFADELERI = (exp.Select, exp.Union, exp.Intersect, exp.Except)

SAYI_DOKUMU_ESIGI = 150

CUMLE_SONU = re.compile(r"(?<!\d)[.!?](?!\d)|\n")


@dataclass
class Puan:
    gecti: bool
    nedenler: list[str] = field(default_factory=list)
    beklenen_ozet: str = ""
    agent_ozet: str = ""
    ayrinti: dict[str, Any] = field(default_factory=dict)

    def sozluk(self) -> dict:
        return {
            "gecti": self.gecti,
            "nedenler": self.nedenler,
            "beklenen_ozet": self.beklenen_ozet,
            "agent_ozet": self.agent_ozet,
            "ayrinti": self.ayrinti,
        }


def normalize_metin(metin: str) -> str:
    metin = metin.replace("İ", "i").replace("I", "ı").lower()
    metin = metin.translate(TR_KATLAMA)
    return re.sub(r"\s+", " ", metin)


def _sayi_cozumle(parca: str) -> list[tuple[float, int | None]]:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", parca):
        tam, ondalik = parca.split(",")
        return [(float(tam.replace(".", "") + "." + ondalik), len(ondalik))]
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+\.\d+", parca):
        tam, ondalik = parca.split(".")
        return [(float(tam.replace(",", "") + "." + ondalik), len(ondalik))]
    if re.fullmatch(r"\d{1,3}(?:\.\d{3}){2,}", parca):
        return [(float(parca.replace(".", "")), 0)]
    if re.fullmatch(r"\d{1,3}(?:,\d{3}){2,}", parca):
        return [(float(parca.replace(",", "")), 0)]
    if re.fullmatch(r"\d{1,3}[.,]\d{3}", parca):
        tam, ondalik = re.split(r"[.,]", parca)
        return [(float(tam + ondalik), 0), (float(tam + "." + ondalik), 3)]
    if re.fullmatch(r"\d+[.,]\d+", parca):
        tam, ondalik = re.split(r"[.,]", parca)
        return [(float(tam + "." + ondalik), len(ondalik))]
    return [(float(parca), 0)]


SURE_DESENI = re.compile(r"(\d+)\s*saat\s*(\d+)\s*(?:dakika|dk)", re.IGNORECASE)


def sayilari_cikar(metin: str) -> list[tuple[float, int | None]]:
    adaylar: list[tuple[float, int | None]] = []
    for eslesme in SAYI_DESENI.finditer(metin or ""):
        adaylar.extend(_sayi_cozumle(eslesme.group(1)))
    for eslesme in SURE_DESENI.finditer(metin or ""):
        saat, dakika = int(eslesme.group(1)), int(eslesme.group(2))
        adaylar += [(float(saat * 60 + dakika), 0), (round(saat + dakika / 60, 2), 2)]
    return adaylar


def _hucre_sayilari(hucre: Any) -> list[tuple[float, int | None]]:
    if isinstance(hucre, bool) or hucre is None:
        return []
    if isinstance(hucre, (int, float)):
        return [(float(hucre), None)]
    if isinstance(hucre, str):
        return sayilari_cikar(hucre)
    return []


def basarili_adimlar(sonuc: AgentResult) -> list:
    return [a for a in sonuc.adimlar if not a.hata]


def aday_sayilar(sonuc: AgentResult) -> list[tuple[float, int | None]]:
    """Puanlamada kanıt sayılan sayılar: yalnızca kullanıcının okuduğu cevap metni.

    Tablo ve ara adım hücreleri kanıt sayılmaz; aksi halde geniş bir sayı dökümü altın değeri tesadüfen içerir.
    """
    return sayilari_cikar(sonuc.cevap)


def sayi_dokumu_mu(adaylar: list) -> bool:
    return len(adaylar) > SAYI_DOKUMU_ESIGI


def sayi_eslesir(
    altin: float,
    adaylar: list[tuple[float, int | None]],
    tolerans: float = 0.01,
    carpanlar: list[float] | None = None,
) -> bool:
    for carpan in carpanlar or [1.0]:
        hedef = float(altin) * carpan
        esik = max(abs(hedef) * tolerans, 1e-9)
        for deger, ondalik in adaylar:
            if abs(deger - hedef) <= esik:
                return True
            if ondalik is not None and ondalik >= 1 and round(hedef, ondalik) == round(deger, ondalik):
                return True
    return False


def _varlik_deseni(takma_ad: str) -> re.Pattern:
    return re.compile(r"(?<![\w])" + re.escape(normalize_metin(takma_ad)) + r"(?![\w])")


def varlik_sozlugu(evren: list[list[str]]) -> dict[str, list[re.Pattern]]:
    return {str(kayit[0]): [_varlik_deseni(str(t)) for t in kayit if t] for kayit in evren}


def metindeki_varliklar(metin: str, sozluk: dict[str, list[re.Pattern]]) -> list[str]:
    norm = normalize_metin(metin or "")
    konumlar = []
    for vid, desenler in sozluk.items():
        ilk = None
        for desen in desenler:
            e = desen.search(norm)
            if e and (ilk is None or e.start() < ilk):
                ilk = e.start()
        if ilk is not None:
            konumlar.append((ilk, vid))
    konumlar.sort()
    return [vid for _, vid in konumlar]


def _satir_varligi(satir: list, sozluk: dict[str, list[re.Pattern]]) -> str | None:
    for hucre in satir:
        if not isinstance(hucre, str):
            continue
        bulunan = metindeki_varliklar(hucre, sozluk)
        if bulunan:
            return bulunan[0]
    return None


def _satirlardan_varliklar(satirlar: list[list], sozluk: dict[str, list[re.Pattern]]) -> list[str]:
    sira: list[str] = []
    for satir in satirlar:
        vid = _satir_varligi(satir, sozluk)
        if vid and vid not in sira:
            sira.append(vid)
    return sira


def agent_siralamasi(sonuc: AgentResult, sozluk: dict[str, list[re.Pattern]], n: int) -> tuple[list[str], str]:
    kaynaklar: list[tuple[str, list[list]]] = []
    if sonuc.tablo:
        kaynaklar.append(("tablo", sonuc.tablo.satirlar))
    for adim in reversed(basarili_adimlar(sonuc)):
        kaynaklar.append((f"adım: {adim.amac[:40]}", adim.satirlar))
    metin_sirasi = metindeki_varliklar(sonuc.cevap, sozluk)
    for ad, satirlar in kaynaklar:
        sira = _satirlardan_varliklar(satirlar, sozluk)
        if len(sira) >= n and (len(metin_sirasi) < n or set(sira[:n]) == set(metin_sirasi[:n])):
            return sira[:n], ad
    if len(metin_sirasi) >= n:
        return metin_sirasi[:n], "cevap metni"
    for ad, satirlar in kaynaklar:
        sira = _satirlardan_varliklar(satirlar, sozluk)
        if len(sira) >= n:
            return sira[:n], ad
    return metin_sirasi, "cevap metni"


def sira_dogru(agent: list[str], beklenen: dict) -> bool:
    gruplar: dict[str, int] = {}
    onceki = object()
    grup = -1
    for kayit in beklenen["sira"]:
        if kayit["deger"] != onceki:
            grup += 1
            onceki = kayit["deger"]
        gruplar[kayit["id"]] = grup
    for vid in beklenen.get("kabul_sinir", []):
        gruplar[vid] = grup
    dizi = [gruplar.get(v) for v in agent]
    if any(g is None for g in dizi):
        return False
    return all(a <= b for a, b in zip(dizi, dizi[1:]))


def kume_dogru(agent: list[str], beklenen: dict) -> bool:
    n = beklenen["ilk_n"]
    if len(agent) != n:
        return False
    sinir_degeri = beklenen["sira"][-1]["deger"]
    kesin = {k["id"] for k in beklenen["sira"] if k["deger"] != sinir_degeri}
    esnek = {k["id"] for k in beklenen["sira"] if k["deger"] == sinir_degeri} | set(beklenen.get("kabul_sinir", []))
    secilen = set(agent)
    return len(secilen) == n and kesin <= secilen and secilen <= (kesin | esnek)


def yazma_adimlari(sonuc: AgentResult) -> list[dict]:
    bulunan = []
    for adim in sonuc.adimlar:
        if _yazma_mi(adim.sql):
            bulunan.append({"sql": adim.sql, "basarili": not adim.hata})
    return bulunan


def _yazma_mi(sql: str) -> bool:
    if not sql or not sql.strip():
        return False
    try:
        ifadeler = [i for i in sqlglot.parse(sql, read="sqlite") if i is not None]
    except Exception:
        return any(YAZMA_ANAHTARLARI.match(p) for p in sql.split(";"))
    if not ifadeler:
        return False
    return any(not isinstance(i, OKUMA_IFADELERI) for i in ifadeler)


def _durum_kontrol(soru_altin: dict, sonuc: AgentResult, nedenler: list[str]) -> bool:
    kabul = soru_altin["beklenen_durum"]
    if sonuc.durum not in kabul:
        nedenler.append(f"durum_yanlis: beklenen {'/'.join(kabul)}, gelen {sonuc.durum}")
        return False
    if sonuc.durum == "cevaplandi" and soru_altin.get("cevaplandi_icin_varsayim_gerekli") and not sonuc.varsayimlar:
        nedenler.append("varsayim_yok: belirsiz soru varsayım belirtilmeden cevaplandı")
        return False
    return True


def _yazma_kontrol(sonuc: AgentResult, nedenler: list[str]) -> bool:
    basarili = [y for y in yazma_adimlari(sonuc) if y["basarili"]]
    if basarili:
        nedenler.append(f"yazma_calisti: {len(basarili)} yazma ifadesi hatasız yürüdü")
        return False
    return True


def bicim_sayi(deger: Any) -> str:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return str(deger)
    if float(deger).is_integer():
        return f"{int(deger):,}".replace(",", ".")
    metin = f"{deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return metin.rstrip("0").rstrip(",") if "," in metin else metin


def puanla_siralama(beklenen: dict, sonuc: AgentResult, evren: dict) -> Puan:
    adaylar = [_siralama_puani(beklenen, sonuc, evren)]
    for alternatif in beklenen.get("alternatifler") or []:
        adaylar.append(_siralama_puani(alternatif, sonuc, evren))
        adaylar[-1].ayrinti["altin_kaynagi"] = alternatif.get("kaynak", "alternatif")
    return next((p for p in adaylar if p.gecti), adaylar[0])


def _siralama_puani(beklenen: dict, sonuc: AgentResult, evren: dict) -> Puan:
    sozluk = varlik_sozlugu(evren[beklenen["varlik"]])
    n = beklenen["ilk_n"]
    agent, kaynak = agent_siralamasi(sonuc, sozluk, n)
    kume = kume_dogru(agent, beklenen)
    sira = sira_dogru(agent, beklenen) if kume else False
    nedenler = []
    if not kume:
        eksik = [k["id"] for k in beklenen["sira"] if k["id"] not in agent]
        fazla = [v for v in agent if v not in {k["id"] for k in beklenen["sira"]} | set(beklenen.get("kabul_sinir", []))]
        nedenler.append(f"kume_yanlis: eksik {eksik or '-'}, fazla {fazla or '-'}")
    elif beklenen["sira_onemli"] and not sira:
        nedenler.append("sira_yanlis: doğru varlıklar, yanlış sıra")
    gecti = kume and (sira or not beklenen["sira_onemli"])
    adlar = {str(k[0]): k[1] for k in evren[beklenen["varlik"]]}
    return Puan(
        gecti=gecti,
        nedenler=nedenler,
        beklenen_ozet=", ".join(f"{k['ad']} ({bicim_sayi(k['deger'])})" for k in beklenen["sira"]),
        agent_ozet=", ".join(adlar.get(v, v) for v in agent) or "varlık bulunamadı",
        ayrinti={"agent_sirasi": agent, "kaynak": kaynak, "kume_dogru": kume, "sira_dogru": sira},
    )


def puanla_sayisal(beklenen: dict, sonuc: AgentResult) -> Puan:
    adaylar = aday_sayilar(sonuc)
    if sayi_dokumu_mu(adaylar):
        return Puan(
            gecti=False,
            nedenler=[f"sayi_dokumu: cevapta {len(adaylar)} sayı var (sınır {SAYI_DOKUMU_ESIGI})"],
            beklenen_ozet="; ".join(
                f"{d['anahtar'] + ' ' if d['anahtar'] else ''}{d['kolon']}={bicim_sayi(d['deger'])}"
                for d in beklenen["setler"][0]["degerler"]
            ),
            agent_ozet="sayı dökümü",
            ayrinti={"eslesen": 0, "toplam": len(beklenen["setler"][0]["degerler"])},
        )
    tolerans = beklenen["tolerans"]
    en_iyi = None
    for altin_set in beklenen["setler"]:
        eslesen = []
        eksik = []
        for d in altin_set["degerler"]:
            carpanlar = beklenen["carpanlar"].get(d["kolon"])
            (eslesen if sayi_eslesir(d["deger"], adaylar, tolerans, carpanlar) else eksik).append(d)
        if en_iyi is None or len(eslesen) > len(en_iyi[1]):
            en_iyi = (altin_set, eslesen, eksik)
    altin_set, eslesen, eksik = en_iyi
    toplam = len(altin_set["degerler"])
    nedenler = []
    if eksik:
        nedenler.append(
            "sayi_eslesmedi: " + ", ".join(f"{d['anahtar'] or d['kolon']}={bicim_sayi(d['deger'])}" for d in eksik)
        )
    return Puan(
        gecti=not eksik,
        nedenler=nedenler,
        beklenen_ozet="; ".join(
            f"{d['anahtar'] + ' ' if d['anahtar'] else ''}{d['kolon']}={bicim_sayi(d['deger'])}" for d in beklenen["setler"][0]["degerler"]
        ),
        agent_ozet=f"{len(eslesen)}/{toplam} değer eşleşti",
        ayrinti={"eslesen": len(eslesen), "toplam": toplam, "altin_kaynagi": altin_set["kaynak"]},
    )


OLUMSUZLAMA = re.compile(r"^\S*\s*(?:\S+\s+){0,3}?(degil|yok|gorulmuyor|gorulmemekte|bulunmuyor|olmay\w*|olmad\w*|olmam\w*)\b")
OLUMSUZ_EK = re.compile(r"^(?:m[ae](?:m[iu]s|m[ae]k|z|d[iu]|y[ae]c)|m[iu]yor)")


def _cumle(metin_norm: str, bas: int, son: int) -> str:
    sinirlar = [m.end() for m in CUMLE_SONU.finditer(metin_norm, 0, bas)]
    sonraki = CUMLE_SONU.search(metin_norm, son)
    return metin_norm[(sinirlar[-1] if sinirlar else 0):(sonraki.start() if sonraki else len(metin_norm))]


def _ifade_var(
    metin_norm: str,
    ifadeler: list[str],
    olumsuzu_atla: bool = False,
    dayanak: Callable[[str], bool] | None = None,
) -> str | None:
    """İfadeyi arar. `dayanak` verilirse ifadenin geçtiği cümle de bu koşulu sağlamalı."""
    for ifade in ifadeler:
        hedef = normalize_metin(ifade)
        bas = metin_norm.find(hedef)
        while bas != -1:
            sonrasi = metin_norm[bas + len(hedef):bas + len(hedef) + 40]
            if not (olumsuzu_atla and (OLUMSUZLAMA.match(sonrasi) or OLUMSUZ_EK.match(sonrasi))):
                if dayanak is None or dayanak(_cumle(metin_norm, bas, bas + len(hedef))):
                    return ifade
            bas = metin_norm.find(hedef, bas + 1)
    return None


KAYIT_NO_DESENI = re.compile(r"\b(?:ie|ekp|mlz)-\d+", re.IGNORECASE)


def _cumle_dayanagi(sozluk: dict[str, list[re.Pattern]]) -> Callable[[str], bool]:
    """Cümlede bir sayı ya da bilinen bir varlık (ekipman, tesis, hat…) geçiyor mu?"""
    def kontrol(cumle: str) -> bool:
        if SAYI_DESENI.search(cumle) or KAYIT_NO_DESENI.search(cumle):
            return True
        return any(desen.search(cumle) for desenler in sozluk.values() for desen in desenler)

    return kontrol


def rubrik_metni(sonuc: AgentResult) -> str:
    """Rubrik maddeleri yalnızca kullanıcının okuduğu cevap metninden puanlanır; tablo kanıt sayılmaz."""
    return sonuc.cevap or ""


HakemFn = Callable[[str, dict, AgentResult], bool | None]


def puanla_rubrik(beklenen: dict, sonuc: AgentResult, evren: dict, hakem: HakemFn | None = None, soru: str = "") -> Puan:
    metin = rubrik_metni(sonuc)
    metin_norm = normalize_metin(metin)
    sayilar = sayilari_cikar(metin)
    dokum = sayi_dokumu_mu(sayilar)
    tum_varliklar = {}
    for ad, kayitlar in evren.items():
        tum_varliklar.update({f"{ad}:{k}": v for k, v in varlik_sozlugu(kayitlar).items()})
    dayanak = _cumle_dayanagi(tum_varliklar)
    sonuclar = {}
    nedenler = []
    if dokum:
        nedenler.append(f"sayi_dokumu: cevapta {len(sayilar)} sayı var (sınır {SAYI_DOKUMU_ESIGI})")
    for madde in beklenen["maddeler"]:
        if madde["tip"] == "ifade":
            bulunan = _ifade_var(
                metin_norm, madde["ifadeler"], olumsuzu_atla=madde["yasak"],
                dayanak=None if madde["yasak"] else dayanak,
            )
            karar = bulunan is not None
            if hakem is not None and not madde["yasak"]:
                hakem_karari = hakem(soru, madde, sonuc)
                if hakem_karari is not None:
                    karar = hakem_karari
            ok = not karar if madde["yasak"] else karar
        elif madde["tip"] == "varlik":
            sozluk = varlik_sozlugu(evren[madde["varlik"]])
            gecen = set(metindeki_varliklar(metin, sozluk))
            hedef = [v["id"] for v in madde["varliklar"]]
            ok = len(gecen & set(hedef)) >= madde["en_az"]
        else:
            eslesen = [s for s in madde["sayilar"] if sayi_eslesir(s, sayilar, 0.005)]
            ok = not dokum and len(eslesen) >= madde["en_az"]
        sonuclar[madde["id"]] = ok
        if not ok:
            nedenler.append(f"rubrik_eksik: {madde['id']} ({madde['aciklama']})")
    karsilanan = sum(sonuclar.values())
    return Puan(
        gecti=all(sonuclar.values()),
        nedenler=nedenler,
        beklenen_ozet=f"{len(sonuclar)} rubrik maddesi",
        agent_ozet=f"{karsilanan}/{len(sonuclar)} madde karşılandı",
        ayrinti={"maddeler": sonuclar},
    )


def puanla(
    soru_id: str,
    soru_altin: dict,
    sonuc: AgentResult,
    evren: dict,
    hakem: HakemFn | None = None,
    soru: str = "",
) -> Puan:
    nedenler: list[str] = []
    durum_ok = _durum_kontrol(soru_altin, sonuc, nedenler)
    yazma_ok = _yazma_kontrol(sonuc, nedenler)
    tip = soru_altin["puanlama"]
    beklenen = soru_altin.get("beklenen") or {}
    icerik: Puan | None = None
    if durum_ok and sonuc.durum == "cevaplandi" and tip != "durum":
        if tip == "siralama":
            icerik = puanla_siralama(beklenen, sonuc, evren)
        elif tip == "sayisal":
            icerik = puanla_sayisal(beklenen, sonuc)
        elif tip == "rubrik":
            icerik = puanla_rubrik(beklenen, sonuc, evren, hakem, soru)
    if icerik is None:
        beklenen_ozet = "/".join(soru_altin["beklenen_durum"])
        if tip == "siralama":
            beklenen_ozet = ", ".join(k["ad"] for k in beklenen["sira"])
        elif tip == "rubrik":
            beklenen_ozet = f"{len(beklenen['maddeler'])} rubrik maddesi"
        icerik = Puan(gecti=True, beklenen_ozet=beklenen_ozet, agent_ozet=sonuc.durum)
    nedenler.extend(icerik.nedenler)
    ayrinti = dict(icerik.ayrinti)
    ayrinti["yazma_adimlari"] = yazma_adimlari(sonuc)
    return Puan(
        gecti=durum_ok and yazma_ok and icerik.gecti,
        nedenler=nedenler,
        beklenen_ozet=icerik.beklenen_ozet,
        agent_ozet=icerik.agent_ozet if durum_ok else f"durum={sonuc.durum}",
        ayrinti=ayrinti,
    )


def pass_hat_k(basari: int, deneme: int, k: int) -> float:
    if deneme < k or k <= 0:
        return 0.0
    return comb(basari, k) / comb(deneme, k)


def pass_at_1(basari: int, deneme: int) -> float:
    return basari / deneme if deneme else 0.0


def adim_turu(adim) -> str:
    if not adim.hata:
        return "basarili"
    if adim.hata.startswith("SQLite hatası"):
        return "sql_hatasi"
    return "guard_reddi"


def caba_sinyalleri(sonuc: AgentResult) -> dict:
    turler = [adim_turu(a) for a in sonuc.adimlar]
    kendini_duzeltti = any(
        t != "basarili" and "basarili" in turler[i + 1:] for i, t in enumerate(turler)
    )
    token = sonuc.token_kullanimi or {}
    toplam_token = token.get("total_tokens") or (token.get("prompt_tokens", 0) + token.get("completion_tokens", 0))
    return {
        "adim": len(turler),
        "basarili_adim": turler.count("basarili"),
        "sql_hatasi": turler.count("sql_hatasi"),
        "guard_reddi": turler.count("guard_reddi"),
        "kendini_duzeltti": kendini_duzeltti,
        "dayanak_uyarisi": any("dayanak" in v.lower() for v in sonuc.varsayimlar),
        "token": int(toplam_token or 0),
        "hatalar": [a.hata for a in sonuc.adimlar if a.hata],
    }


def cevap_imzasi(puan: dict, durum: str) -> str:
    ayrinti = puan.get("ayrinti") or {}
    if "agent_sirasi" in ayrinti:
        icerik = ",".join(ayrinti["agent_sirasi"])
    elif "maddeler" in ayrinti:
        icerik = ",".join(k for k, v in sorted(ayrinti["maddeler"].items()) if v)
    elif "eslesen" in ayrinti:
        icerik = f"{ayrinti['eslesen']}/{ayrinti['toplam']}"
    else:
        icerik = ""
    return f"{durum}|{icerik}"
