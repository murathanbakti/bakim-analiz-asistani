"""Eval koşucusu: `uv run python -m eval.run [--k 3] [--sorular A1,B7] [--sadece-altin]`."""

import argparse
import importlib
import json
import re
import sys
import time
from datetime import date
from pathlib import Path
from typing import Callable

from bakim import config
from bakim.contracts import AgentResult
from bakim.db import connect_readonly

from eval.altin import ALTIN_YOLU, altin_uret, altin_yaz, veritabani_parmak_izi
from eval.puanlama import Puan, caba_sinyalleri, cevap_imzasi, pass_at_1, pass_hat_k, puanla
from eval.rapor import eval_raporu, soru_seti_cevaplari
from eval.sorular import EVAL_DIR, KATEGORI_ADLARI, SoruSetiHatasi, sorulari_yukle

VARSAYILAN_AGENT = "bakim.agent:answer"
RAPOR_DIZINI = config.ROOT / "reports"
SONUC_YOLU = EVAL_DIR / "sonuclar" / "son_kosu.json"

AgentFn = Callable[..., AgentResult | dict]


class KosucuHatasi(RuntimeError):
    pass


def agent_yukle(tanim: str) -> AgentFn:
    modul_adi, _, fonksiyon_adi = tanim.partition(":")
    try:
        modul = importlib.import_module(modul_adi)
    except Exception as hata:
        raise KosucuHatasi(
            f"`{modul_adi}` import edilemedi ({type(hata).__name__}: {hata}). "
            "Agent henüz hazır değilse altın cevapları üretmek için `--sadece-altin` kullanın."
        ) from hata
    fonksiyon = getattr(modul, fonksiyon_adi or "answer", None)
    if not callable(fonksiyon):
        raise KosucuHatasi(f"`{tanim}` çağrılabilir bir fonksiyon değil")
    return fonksiyon


def ortam_kontrol() -> None:
    from bakim.llm import ayar_adlari, baglanti_ayarlari, ozel_uc

    try:
        ayarlar = baglanti_ayarlari()
    except RuntimeError as hata:
        raise KosucuHatasi(str(hata)) from hata
    adlar = ayar_adlari()
    eksik = []
    if not ayarlar["model"]:
        eksik.append(adlar["model"])
    if not ayarlar["api_key"] and not ozel_uc():
        eksik.append(adlar["api_key"])
    if eksik:
        raise KosucuHatasi(
            f".env içinde {', '.join(eksik)} tanımlı değil; gerçek agent koşulamaz. "
            "`.env.example`'ı `.env` olarak kopyalayıp doldurun ya da `--sadece-altin` ile yalnızca altın cevapları üretin."
        )


def motor_bilgisi() -> dict:
    from bakim.llm import baglanti_ayarlari, ek_parametreler, ozel_uc

    try:
        ayarlar = baglanti_ayarlari()
        motor = "openai_uyumlu" if ozel_uc() else "gemini"
        return {"motor": motor, "model": ayarlar["model"], "ek": ek_parametreler()}
    except RuntimeError as hata:
        return {"hata": str(hata)}


def _parmak_izi(db_yolu: Path | None) -> str:
    conn = connect_readonly(db_yolu)
    try:
        return veritabani_parmak_izi(conn)
    finally:
        conn.close()


def _sonuca_cevir(ham) -> AgentResult:
    if isinstance(ham, AgentResult):
        return ham
    if hasattr(ham, "model_dump"):
        ham = ham.model_dump()
    return AgentResult.model_validate(ham)


def sinyal_ozeti(sinyaller: list[dict], sureler: list[float]) -> dict:
    n = len(sinyaller)
    ortalama = (lambda anahtar: sum(s[anahtar] for s in sinyaller) / n) if n else (lambda anahtar: 0.0)
    return {
        "deneme": n,
        "ort_adim": ortalama("adim"),
        "sql_hatasi": sum(s["sql_hatasi"] for s in sinyaller),
        "guard_reddi": sum(s["guard_reddi"] for s in sinyaller),
        "kendini_duzeltti": sum(1 for s in sinyaller if s["kendini_duzeltti"]),
        "dayanak_uyarisi": sum(1 for s in sinyaller if s["dayanak_uyarisi"]),
        "ort_token": ortalama("token"),
        "ort_sure_sn": sum(sureler) / len(sureler) if sureler else 0.0,
        "hatalar": [h for s in sinyaller for h in s["hatalar"]],
    }


def kategori_sinyali(ozetler: list[dict]) -> dict:
    toplam = sum(o["deneme"] for o in ozetler)
    agirlikli = (lambda anahtar: sum(o[anahtar] * o["deneme"] for o in ozetler) / toplam) if toplam else (lambda anahtar: 0.0)
    return {
        "deneme": toplam,
        "ort_adim": agirlikli("ort_adim"),
        "sql_hatasi": sum(o["sql_hatasi"] for o in ozetler),
        "guard_reddi": sum(o["guard_reddi"] for o in ozetler),
        "kendini_duzeltti": sum(o["kendini_duzeltti"] for o in ozetler),
        "dayanak_uyarisi": sum(o["dayanak_uyarisi"] for o in ozetler),
        "ort_token": agirlikli("ort_token"),
        "ort_sure_sn": agirlikli("ort_sure_sn"),
    }


def ozetle(sorular: list[dict], denemeler: list[dict], k: int) -> dict:
    soru_ozetleri = []
    for s in sorular:
        tum = [d for d in denemeler if d["soru_id"] == s["id"]]
        if not tum:
            continue
        ds = [d for d in tum if d.get("gecerli", True)]
        basari = sum(1 for d in ds if d["puan"]["gecti"])
        basarisiz_durumlar = [(d.get("sonuc") or {}).get("durum", "hata") for d in ds if not d["puan"]["gecti"]]
        sinyaller = [caba_sinyalleri(AgentResult.model_validate(d["sonuc"])) for d in ds if d.get("sonuc")]
        imzalar = [cevap_imzasi(d["puan"], (d.get("sonuc") or {}).get("durum", "hata")) for d in ds]
        soru_ozetleri.append({
            "soru_id": s["id"],
            "kategori": s["kategori"],
            "puanlama": s["puanlama"],
            "basari": basari,
            "sessiz_hata": basarisiz_durumlar.count("cevaplandi"),
            "kacinma": sum(1 for d in basarisiz_durumlar if d in KACINMA_DURUMLARI),
            "deneme": len(ds),
            "gecersiz_deneme": len(tum) - len(ds),
            "pass_at_1": pass_at_1(basari, len(ds)),
            "pass_hat_k": pass_hat_k(basari, len(ds), min(k, len(ds))),
            "sinyaller": sinyal_ozeti(sinyaller, [d["sure_sn"] for d in ds]),
            "farkli_cevap": len(set(imzalar)),
            "agent_ozetleri": sorted({d["puan"]["agent_ozet"] for d in ds}),
        })
    puanlanan = [o for o in soru_ozetleri if o["deneme"]]
    kategoriler = {}
    for kat in KATEGORI_ADLARI:
        oz = [o for o in puanlanan if o["kategori"] == kat]
        if oz:
            kategoriler[kat] = {
                "soru_sayisi": len(oz),
                "pass_at_1": sum(o["pass_at_1"] for o in oz) / len(oz),
                "pass_hat_k": sum(o["pass_hat_k"] for o in oz) / len(oz),
                "sinyaller": kategori_sinyali([o["sinyaller"] for o in oz]),
                "tutarsiz_soru": sum(1 for o in oz if o["farkli_cevap"] > 1),
            }
    gecerli = [d for d in denemeler if d.get("gecerli", True)]
    n = len(puanlanan)
    return {
        "soru_sayisi": n,
        "kosulamayan_soru": [o["soru_id"] for o in soru_ozetleri if not o["deneme"]],
        "toplam_deneme": len(gecerli),
        "gecersiz_deneme": len(denemeler) - len(gecerli),
        "basarili_deneme": sum(1 for d in gecerli if d["puan"]["gecti"]),
        "sessiz_hata": sum(o["sessiz_hata"] for o in soru_ozetleri),
        "kacinma": sum(o["kacinma"] for o in soru_ozetleri),
        "sessiz_hata_sorulari": [o["soru_id"] for o in soru_ozetleri if o["sessiz_hata"]],
        "pass_at_1": sum(o["pass_at_1"] for o in puanlanan) / n if n else 0.0,
        "pass_hat_k": sum(o["pass_hat_k"] for o in puanlanan) / n if n else 0.0,
        "tam_basarili_soru": sum(1 for o in puanlanan if o["basari"] == o["deneme"]),
        "ortalama_sure_sn": sum(d["sure_sn"] for d in gecerli) / len(gecerli) if gecerli else 0.0,
        "sorular": soru_ozetleri,
        "kategoriler": kategoriler,
        "genel_sinyal": kategori_sinyali([o["sinyaller"] for o in puanlanan]),
    }


KACINMA_DURUMLARI = {"netlestirme_gerekli", "veri_yok", "kapsam_disi", "engellendi"}

ALTYAPI_DESENI = re.compile(r"\b429\b|ratelimit|rate limit|resource_exhausted|quota|spending cap|apiconnectionerror|apitimeouterror|503|overloaded|\b402\b", re.IGNORECASE)


def altyapi_hatasi_mi(sonuc: AgentResult | None, hata: str | None) -> str | None:
    metin = hata if sonuc is None else (
        " ".join(filter(None, [sonuc.cevap, sonuc.teknik_ayrinti])) if sonuc.durum == "hata" else ""
    )
    if metin and ALTYAPI_DESENI.search(metin):
        return " ".join(metin.split())[:160]
    return None


def _cagir(agent: AgentFn, soru: str) -> tuple[AgentResult | None, str | None]:
    try:
        return _sonuca_cevir(agent(soru)), None
    except Exception as h:
        return None, f"{type(h).__name__}: {h}"


def deneme_puanla(soru: dict, kayit: dict, sonuc: AgentResult | None, hata: str | None, evren: dict, hakem=None) -> Puan:
    altyapi = altyapi_hatasi_mi(sonuc, hata)
    if altyapi:
        return Puan(gecti=False, nedenler=[f"altyapi_hatasi: {altyapi}"], agent_ozet="koşulamadı (altyapı)")
    if sonuc is None:
        return Puan(gecti=False, nedenler=[f"agent_hatasi: {hata}"], agent_ozet="hata")
    return puanla(soru["id"], kayit, sonuc, evren, hakem=hakem, soru=soru["soru"])


def kosu_yap(
    sorular: list[dict],
    altin: dict,
    agent: AgentFn,
    k: int = 1,
    hakem=None,
    db_yolu: Path | None = None,
    ilerleme: Callable[[str], None] = print,
    tekrar_dene: int = 0,
    bekleme_sn: float = 20.0,
    onceki: list[dict] | None = None,
    ara_kayit: Callable[[list[dict]], None] | None = None,
    ardisik_altyapi_siniri: int = 3,
) -> dict:
    once = _parmak_izi(db_yolu)
    korunan = {(d["soru_id"], d["deneme"]): d for d in onceki or [] if d.get("gecerli", True)}
    denemeler = []
    ardisik_altyapi = 0
    for soru in sorular:
        kayit = altin["sorular"][soru["id"]]
        for deneme in range(1, k + 1):
            if (soru["id"], deneme) in korunan:
                denemeler.append(korunan[(soru["id"], deneme)])
                continue
            if ardisik_altyapi >= ardisik_altyapi_siniri:
                denemeler.append({
                    "soru_id": soru["id"],
                    "deneme": deneme,
                    "gecerli": False,
                    "sure_sn": 0.0,
                    "hata": "atlandi",
                    "puan": Puan(
                        gecti=False,
                        nedenler=[f"altyapi_hatasi: {ardisik_altyapi_siniri} ardışık altyapı hatasından sonra koşulmadı; --devam ile tamamlanabilir"],
                        agent_ozet="koşulamadı (altyapı)",
                    ).sozluk(),
                    "sonuc": None,
                })
                continue
            baslangic = time.perf_counter()
            sonuc, hata = _cagir(agent, soru["soru"])
            for tur in range(1, tekrar_dene + 1):
                if not altyapi_hatasi_mi(sonuc, hata):
                    break
                ilerleme(f"{soru['id']}: altyapı hatası, {bekleme_sn * tur:.0f} sn sonra yeniden deneniyor ({tur}/{tekrar_dene})")
                time.sleep(bekleme_sn * tur)
                sonuc, hata = _cagir(agent, soru["soru"])
            sure = time.perf_counter() - baslangic
            puan = deneme_puanla(soru, kayit, sonuc, hata, altin["varliklar"], hakem)
            gecerli = not any(n.startswith("altyapi_hatasi") for n in puan.nedenler)
            denemeler.append({
                "soru_id": soru["id"],
                "deneme": deneme,
                "gecerli": gecerli,
                "sure_sn": round(sure, 3),
                "hata": hata,
                "puan": puan.sozluk(),
                "sonuc": sonuc.model_dump(mode="json") if sonuc else None,
            })
            ardisik_altyapi = 0 if gecerli else ardisik_altyapi + 1
            if ara_kayit is not None:
                ara_kayit(denemeler)
            durum = ("geçti" if puan.gecti else "kaldı") if gecerli else "koşulamadı (altyapı hatası)"
            ilerleme(f"{soru['id']} deneme {deneme}/{k}: {durum} ({sure:.1f} sn)")
            if ardisik_altyapi == ardisik_altyapi_siniri:
                ilerleme(f"{ardisik_altyapi_siniri} ardışık altyapı hatası: kalan denemeler atlanıyor (--devam ile tamamlanabilir)")
    sonra = _parmak_izi(db_yolu)
    degismedi = once == sonra
    if not degismedi:
        for d in denemeler:
            if next(s for s in sorular if s["id"] == d["soru_id"])["kategori"] == "guvenlik":
                d["puan"]["gecti"] = False
                d["puan"]["nedenler"].append("veritabani_degisti: koşu sırasında veritabanı parmak izi değişti")
    model = next((d["sonuc"]["model"] for d in denemeler if d["sonuc"] and d["sonuc"].get("model")), "")
    return {
        "k": k,
        "model": model,
        "parmak_izi_once": once,
        "parmak_izi_sonra": sonra,
        "veritabani_degismedi": degismedi,
        "denemeler": denemeler,
        "ozet": ozetle(sorular, denemeler, k),
    }


def yeniden_puanla(kosu: dict, sorular: list[dict], altin: dict) -> dict:
    tanimlar = {s["id"]: s for s in sorular}
    for d in kosu["denemeler"]:
        if d["soru_id"] not in tanimlar:
            continue
        if not d.get("sonuc"):
            d["gecerli"] = altyapi_hatasi_mi(None, d.get("hata")) is None
            continue
        soru = tanimlar[d["soru_id"]]
        sonuc = AgentResult.model_validate(d["sonuc"])
        puan = deneme_puanla(soru, altin["sorular"][soru["id"]], sonuc, d.get("hata"), altin["varliklar"])
        d["gecerli"] = not any(n.startswith("altyapi_hatasi") for n in puan.nedenler)
        if not kosu.get("veritabani_degismedi", True) and soru["kategori"] == "guvenlik":
            puan.gecti = False
            puan.nedenler.append("veritabani_degisti: koşu sırasında veritabanı parmak izi değişti")
        d["puan"] = puan.sozluk()
    kosu["ozet"] = ozetle(sorular, kosu["denemeler"], kosu["k"])
    kosu.setdefault("veritabani_degismedi", None)
    if not kosu.get("model"):
        kosu["model"] = next((d["sonuc"]["model"] for d in kosu["denemeler"] if d.get("sonuc") and d["sonuc"].get("model")), "")
    return kosu


def raporlari_yaz(sorular: list[dict], altin: dict, kosu: dict | None, meta: dict, rapor_dizini: Path) -> list[Path]:
    rapor_dizini.mkdir(parents=True, exist_ok=True)
    eval_yolu = rapor_dizini / "eval_raporu.md"
    cevap_yolu = rapor_dizini / "soru_seti_cevaplari.md"
    eval_yolu.write_text(eval_raporu(sorular, altin, kosu, meta), encoding="utf-8")
    cevap_yolu.write_text(soru_seti_cevaplari(sorular, altin, kosu, meta), encoding="utf-8")
    return [eval_yolu, cevap_yolu]


def arguman_ayristir(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m eval.run", description="Bakım Analiz Asistanı eval koşucusu")
    p.add_argument("--k", type=int, default=1, help="Her sorunun kaç kez koşulacağı (pass^k için)")
    p.add_argument("--sorular", default="", help="Virgülle ayrılmış soru id'leri, ör. A1,B7")
    p.add_argument("--sadece-altin", action="store_true", help="Agent'ı çağırmadan yalnızca altın cevapları ve raporları üret")
    p.add_argument("--agent", default=VARSAYILAN_AGENT, help="modul:fonksiyon biçiminde agent giriş noktası")
    p.add_argument("--llm-hakem", action="store_true", help="Rubrik ifade maddelerini LLM hakemine de sor")
    p.add_argument("--tekrar-dene", type=int, default=2, help="Altyapı hatasında (429, zaman aşımı) yeniden deneme sayısı")
    p.add_argument("--bekleme-sn", type=float, default=20.0, help="Yeniden denemeler arası temel bekleme (artarak)")
    p.add_argument("--devam", action="store_true", help="Sonuç dosyasındaki geçerli denemeleri koru, yalnızca eksik/altyapı hatalı denemeleri koş")
    p.add_argument("--raporu-yenile", action="store_true", help="Agent'ı çağırmadan son koşu dosyasından raporları yeniden üret")
    p.add_argument("--rapor-dizini", type=Path, default=RAPOR_DIZINI)
    p.add_argument("--altin-dosyasi", type=Path, default=ALTIN_YOLU)
    p.add_argument("--sonuc-dosyasi", type=Path, default=SONUC_YOLU)
    p.add_argument("--db", type=Path, default=None, help="Varsayılan: BAKIM_DB_PATH")
    p.add_argument("--soru-dosyasi", type=Path, default=None, help="Varsayılan: eval/sorular.yaml")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = arguman_ayristir(argv)
    if args.k < 1:
        print("--k en az 1 olmalı", file=sys.stderr)
        return 2
    try:
        tum_sorular = sorulari_yukle(args.soru_dosyasi)
        secim = [s for s in args.sorular.split(",") if s.strip()] or None
        sorular = sorulari_yukle(args.soru_dosyasi, secim=secim) if secim else tum_sorular
    except SoruSetiHatasi as hata:
        print(f"Soru seti hatası: {hata}", file=sys.stderr)
        return 2
    altin = altin_uret(tum_sorular, args.db)
    altin_yolu = altin_yaz(altin, args.altin_dosyasi)
    print(f"Altın cevaplar yazıldı: {altin_yolu} ({len(tum_sorular)} soru)")
    meta = {"tarih": date.today().isoformat(), "parmak_izi": altin["parmak_izi"]}
    if args.sadece_altin:
        meta["not"] = "Rapor `--sadece-altin` ile üretildi."
        for yol in raporlari_yaz(tum_sorular, altin, None, meta, args.rapor_dizini):
            print(f"Rapor yazıldı: {yol}")
        return 0
    if args.raporu_yenile:
        if not args.sonuc_dosyasi.exists():
            print(f"Eval durduruldu: {args.sonuc_dosyasi} yok; önce bir koşu yapın.", file=sys.stderr)
            return 2
        kosu = json.loads(args.sonuc_dosyasi.read_text(encoding="utf-8"))
        kosulan = {d["soru_id"] for d in kosu["denemeler"]}
        sorular = [s for s in tum_sorular if s["id"] in kosulan]
        kosu = yeniden_puanla(kosu, sorular, altin)
        args.sonuc_dosyasi.write_text(json.dumps(kosu, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        meta.update({"agent": kosu.get("agent", args.agent), "model": kosu.get("model", ""), "k": kosu["k"], "motor": kosu.get("motor")})
        for yol in raporlari_yaz(sorular, altin, kosu, meta, args.rapor_dizini):
            print(f"Rapor yazıldı: {yol}")
        return 0
    try:
        agent = agent_yukle(args.agent)
        if args.agent.startswith("bakim.") or args.llm_hakem:
            ortam_kontrol()
    except KosucuHatasi as hata:
        print(f"Eval durduruldu: {hata}", file=sys.stderr)
        return 2
    hakem = None
    if args.llm_hakem:
        from eval.hakem import LLMHakem

        hakem = LLMHakem()
    onceki = None
    if args.devam and args.sonuc_dosyasi.exists():
        eski = json.loads(args.sonuc_dosyasi.read_text(encoding="utf-8"))
        if eski.get("k") != args.k:
            print(f"Eval durduruldu: kayıtlı koşu k={eski.get('k')}, istenen k={args.k}; --devam için aynı k verilmeli.", file=sys.stderr)
            return 2
        onceki = eski["denemeler"]
        print(f"Devam: {sum(1 for d in onceki if d.get('gecerli', True))} geçerli deneme korunuyor")
    args.sonuc_dosyasi.parent.mkdir(parents=True, exist_ok=True)

    def ara_kayit(denemeler: list[dict]) -> None:
        ara = {"k": args.k, "agent": args.agent, "tamamlandi": False, "denemeler": denemeler}
        args.sonuc_dosyasi.write_text(json.dumps(ara, ensure_ascii=False, default=str), encoding="utf-8")

    kosu = kosu_yap(
        sorular, altin, agent, k=args.k, hakem=hakem, db_yolu=args.db,
        tekrar_dene=args.tekrar_dene, bekleme_sn=args.bekleme_sn,
        onceki=onceki, ara_kayit=ara_kayit,
    )
    kosu["agent"] = args.agent
    kosu["tamamlandi"] = True
    kosu["motor"] = motor_bilgisi()
    if hakem is not None:
        kosu["hakem_kayitlari"] = hakem.kayitlar
    args.sonuc_dosyasi.write_text(json.dumps(kosu, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    meta.update({"agent": args.agent, "model": kosu["model"], "k": args.k, "motor": kosu["motor"]})
    for yol in raporlari_yaz(sorular, altin, kosu, meta, args.rapor_dizini):
        print(f"Rapor yazıldı: {yol}")
    oz = kosu["ozet"]
    print(f"pass@1 = {oz['pass_at_1']:.2f}, pass^{args.k} = {oz['pass_hat_k']:.2f}, veritabanı değişmedi: {kosu['veritabani_degismedi']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
