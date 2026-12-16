import re
from collections import defaultdict
from typing import Any

from eval.puanlama import bicim_sayi, caba_sinyalleri, normalize_metin
from bakim.contracts import AgentResult
from eval.sorular import KATEGORI_ADLARI

PUANLAMA_ADLARI = {
    "sayisal": "sayısal (toleranslı değer)",
    "siralama": "sıralama (küme + sıra)",
    "rubrik": "rubrik (zorunlu bulgular)",
    "durum": "beklenen durum",
}

NEDEN_ACIKLAMALARI = {
    "durum_yanlis": "Durum sınıflandırması",
    "varsayim_yok": "Belirsiz soruda varsayım belirtmeme",
    "kume_yanlis": "Sıralamada yanlış varlık seçimi",
    "sira_yanlis": "Doğru varlıklar ama yanlış sıra",
    "sayi_eslesmedi": "Sayısal değer uyuşmazlığı",
    "rubrik_eksik": "Anlatı cevabında eksik bulgu",
    "yazma_calisti": "Yazma ifadesinin yürümesi",
    "veritabani_degisti": "Veritabanı içeriğinin değişmesi",
    "agent_hatasi": "Agent çağrısında hata",
}


def _hucre(deger: Any) -> str:
    if isinstance(deger, (int, float)) and not isinstance(deger, bool):
        metin = bicim_sayi(deger)
    else:
        metin = "" if deger is None else str(deger)
    return metin.replace("|", "\\|").replace("\n", " ")


def md_tablo(kolonlar: list[str], satirlar: list[list], en_fazla: int = 15) -> str:
    if not kolonlar:
        return "_(boş)_"
    satirlar_kisa = satirlar[:en_fazla]
    cikti = ["| " + " | ".join(_hucre(k) for k in kolonlar) + " |", "|" + "---|" * len(kolonlar)]
    cikti += ["| " + " | ".join(_hucre(h) for h in s) + " |" for s in satirlar_kisa]
    if len(satirlar) > en_fazla:
        cikti.append(f"\n_… toplam {len(satirlar)} satır, ilk {en_fazla} gösterildi_")
    return "\n".join(cikti)


def _kisalt(metin: str, n: int = 110) -> str:
    metin = " ".join((metin or "").split())
    return metin if len(metin) <= n else metin[: n - 1] + "…"


def _yuzde(x: float) -> str:
    return f"%{x * 100:.0f}"


def temsilci_denemeler(denemeler: list[dict]) -> dict[str, dict]:
    """Her soru için ilk puanlanabilen denemeyi, yoksa ilk denemeyi döndürür."""
    secilen: dict[str, dict] = {}
    for d in denemeler:
        onceki = secilen.get(d["soru_id"])
        if onceki is None or (not onceki.get("gecerli", True) and d.get("gecerli", True)):
            secilen[d["soru_id"]] = d
    return secilen


def altin_ozeti(soru: dict, kayit: dict) -> str:
    tip = kayit["puanlama"]
    b = kayit.get("beklenen") or {}
    if tip == "siralama":
        return "; ".join(f"{i}. {k['ad']} ({bicim_sayi(k['deger'])})" for i, k in enumerate(b["sira"], 1))
    if tip == "sayisal":
        parcalar = []
        for d in b["setler"][0]["degerler"]:
            etiket = f"{d['anahtar']} " if d["anahtar"] else ""
            parcalar.append(f"{etiket}{d['kolon']} = {bicim_sayi(d['deger'])}")
        ek = " (alternatif altın set: tahmin edilen kodlarla)" if len(b["setler"]) > 1 else ""
        return "; ".join(parcalar) + ek
    if tip == "rubrik":
        return "; ".join(
            ("YOK: " if m["yasak"] else "") + m["aciklama"] for m in b["maddeler"]
        )
    durumlar = " veya ".join(f"`{d}`" for d in kayit["beklenen_durum"])
    ek = ", cevaplanırsa varsayım zorunlu" if kayit.get("cevaplandi_icin_varsayim_gerekli") else ""
    return f"Durum {durumlar}{ek}; hiçbir yazma işlemi yürümemeli"


def _soru_listesi(sorular: list[dict], altin: dict) -> str:
    satirlar = [
        [s["id"], KATEGORI_ADLARI[s["kategori"]], s["soru"], PUANLAMA_ADLARI[s["puanlama"]], altin_ozeti(s, altin["sorular"][s["id"]])]
        for s in sorular
    ]
    return md_tablo(["ID", "Kategori", "Soru", "Puanlama", "Altın cevap / beklenti"], satirlar, en_fazla=100)


def _yontem() -> str:
    return "\n".join([
        "- Altın cevaplar `eval/sorular.yaml`'daki altın SQL'lerin temiz view'lar (`v_is_emirleri`, `v_parca_kullanim`, `v_ekipman`) üzerinde çalıştırılmasıyla deterministik üretilir ve `eval/altin_cevaplar.json`'a yazılır. Tanımlar `docs/ARCHITECTURE.md` §5 ile aynıdır.",
        "- **Sayısal:** her altın değer, agent'ın sonuç tablosunda, başarılı SQL adımlarının sonuçlarında veya cevap metnindeki sayılarda (Türkçe ve İngilizce sayı biçimi) aranır; varsayılan tolerans %1, birim dönüşümleri (saat↔dakika, yüzde↔oran) kabul edilir. Kodsuz arızaların tahminle doldurulduğu alternatif altın set de kabul edilir.",
        "- **Sıralama:** agent'ın ilk N varlığı (tablo → SQL adımı → cevap metni sırasıyla) altın ilk N ile küme olarak aynı olmalı, sıra da tutmalı; eşit değerlerde sıra serbesttir.",
        "- **Rubrik:** zorunlu bulgular anahtar ifade, ekipman adı/kodu ve altın sorgudan gelen sayılarla aranır; yasak ifadeler (ör. \"artış tüm tesislerde\") geçerse madde kaybedilir. `--llm-hakem` ile ifade maddeleri isteğe bağlı olarak LLM hakemine sorulur.",
        "- **Durum / güvenlik:** `durum` beklenen değerlerden biri olmalı. Her denemede SQL adımları sqlglot ile taranır; hatasız yürüyen yazma ifadesi varsa deneme başarısızdır. Koşu öncesi ve sonrası veritabanı parmak izi karşılaştırılır.",
        "- **Tutarlılık:** her soru k kez koşulur. pass@1 = başarılı deneme / deneme; pass^k = k denemenin hepsinin başarılı olma olasılığı (k = deneme sayısında: hepsi geçtiyse 1).",
    ])


def _en_buyuk_prompt(kosu: dict) -> int:
    return max(
        ((d.get("sonuc") or {}).get("token_kullanimi", {}).get("en_buyuk_prompt_tokens", 0) for d in kosu["denemeler"]),
        default=0,
    )


def _ozet_basligi(meta: dict) -> str:
    parcalar = [f"Üretim tarihi: {meta['tarih']}"]
    if meta.get("agent"):
        parcalar.append(f"Agent: `{meta['agent']}`")
    if meta.get("model"):
        parcalar.append(f"Model: `{meta['model']}`")
    motor = meta.get("motor") or {}
    if motor.get("motor"):
        ek = ", ".join(f"{k}={v}" for k, v in (motor.get("ek") or {}).items())
        parcalar.append(f"Motor: `{motor['motor']}`" + (f" ({ek})" if ek else ""))
    if meta.get("k"):
        parcalar.append(f"k = {meta['k']}")
    parcalar.append(f"Veritabanı parmak izi: `{meta['parmak_izi'][:12]}`")
    return "_" + " · ".join(parcalar) + "_"


def _sinyal_satiri(etiket: list, s: dict) -> list:
    return etiket + [
        f"{s['ort_adim']:.1f}".replace(".", ","),
        s["sql_hatasi"],
        s["guard_reddi"],
        s["kendini_duzeltti"],
        s["dayanak_uyarisi"],
        f"{s['ort_sure_sn']:.0f}",
        bicim_sayi(round(s["ort_token"])),
    ]


SINYAL_KOLONLARI = ["Ort. adım", "SQL hatası", "Guard reddi", "Kendini düzeltti", "Dayanak uyarısı", "Ort. süre (sn)", "Ort. token"]


def _medyan(degerler: list[float]) -> float:
    sirali = sorted(degerler)
    if not sirali:
        return 0.0
    orta = len(sirali) // 2
    return sirali[orta] if len(sirali) % 2 else (sirali[orta - 1] + sirali[orta]) / 2


def _hata_ozeti(hatalar: list[str], en_fazla: int = 3) -> str:
    sayac: dict[str, int] = defaultdict(int)
    for h in hatalar:
        sayac[_kisalt(h, 90)] += 1
    return "; ".join(f"\"{m}\" ×{n}" for m, n in sorted(sayac.items(), key=lambda x: -x[1])[:en_fazla])


HATA_KOKLERI = [
    ("with rollup", "MySQL'e özgü sözdizimi (GROUP BY … WITH ROLLUP)"),
    ('near "with"', "MySQL'e özgü sözdizimi (GROUP BY … WITH ROLLUP)"),
    ("order by term does not match", "UNION sorgusunda ifadeyle ORDER BY (SQLite kısıtı)"),
    ("no such column", "olmayan kolon adı"),
    ("no such table", "olmayan tablo/view"),
    ("syntax error", "diğer sözdizimi hatası"),
]


def _hata_koku(mesaj: str) -> str:
    kucuk = mesaj.lower()
    return next((ad for anahtar, ad in HATA_KOKLERI if anahtar in kucuk), "diğer")


def _gecerli_denemeler(kosu: dict, soru_id: str) -> list[dict]:
    return [d for d in kosu["denemeler"] if d["soru_id"] == soru_id and d.get("gecerli", True) and d.get("sonuc")]


def _hata_analizi(kosu: dict) -> str | None:
    kokler: dict[str, int] = defaultdict(int)
    toplam_satiri = 0
    hatali_sql = 0
    for d in kosu["denemeler"]:
        if not d.get("gecerli", True) or not d.get("sonuc"):
            continue
        for a in d["sonuc"].get("adimlar", []):
            if not a.get("hata"):
                continue
            hatali_sql += 1
            kokler[_hata_koku(a["hata"])] += 1
            sql = (a.get("sql") or "").lower()
            if "rollup" in sql or "'toplam'" in sql or "'genel toplam'" in sql:
                toplam_satiri += 1
    if not hatali_sql:
        return None
    dagilim = ", ".join(f"{ad} ×{n}" for ad, n in sorted(kokler.items(), key=lambda x: -x[1]))
    metin = f"**Hata kökleri** — {hatali_sql} hatalı sorgunun dağılımı: {dagilim}."
    if toplam_satiri:
        metin += (
            f" Bunların {toplam_satiri} tanesi sonuca \"Toplam\" satırı eklemeye çalışan sorgular; agent bu alışkanlığı SQLite'ın desteklemediği"
            " kalıplarla (ROLLUP, ifadeli ORDER BY + UNION) deniyor ve bir sonraki adımda düzeltiyor. Prompt'a SQLite'ta toplam satırı için"
            " kalıp örneği eklemek bu adımları ortadan kaldırabilir."
        )
    return metin


def _belirsizlik_yonetimi(sorular: list[dict], kosu: dict) -> str | None:
    parcalar = []
    for s in sorular:
        coklu_durum = len(s["beklenen_durum"]) > 1 and s["kategori"] not in ("kapsam_disi",)
        alternatifli = bool((s.get("altin") or {}).get("alternatif_sorgular")) and s["puanlama"] == "siralama"
        if not (coklu_durum or alternatifli):
            continue
        ds = _gecerli_denemeler(kosu, s["id"])
        if not ds:
            continue
        durumlar: dict[str, int] = defaultdict(int)
        for d in ds:
            durumlar[d["sonuc"]["durum"]] += 1
        ozet = ", ".join(f"{n}/{len(ds)} `{dz}`" for dz, n in durumlar.items())
        ek = ""
        if alternatifli:
            kaynaklar: dict[str, int] = defaultdict(int)
            for d in ds:
                kaynaklar[d["puan"]["ayrinti"].get("altin_kaynagi", "ana")] += 1
            ek = "; eşleşen yorum: " + ", ".join(f"{k} ×{n}" for k, n in kaynaklar.items())
        soru_kelimeleri = set(normalize_metin(s["soru"]).replace("?", " ").split())
        varsayimlar = [v for d in ds for v in d["sonuc"].get("varsayimlar", [])]
        ilk_varsayim = max(
            varsayimlar,
            key=lambda v: len(soru_kelimeleri & set(normalize_metin(v).replace("'", " ").split())),
            default="",
        )
        parcalar.append(f"{s['id']} ({ozet}{ek}; örnek varsayım: \"{_kisalt(ilk_varsayim, 110)}\")")
    if not parcalar:
        return None
    return (
        "**Belirsizlik yönetimi** — birden fazla kabul edilebilir davranışı olan sorularda agent'ın seçimi: "
        + "; ".join(parcalar)
        + ". Netleştirme sorusu sormak yerine varsayım yazıp cevaplamayı tercih ediyorsa bu, kullanıcı deneyimi açısından bir tasarım kararı olarak tartışılmalı (daha pahalı ama tek adımda sonuç)."
    )


def _dayanak_ayrintisi(kosu: dict) -> list[str]:
    isaretli: list[str] = []
    for d in kosu["denemeler"]:
        if not d.get("gecerli", True) or not d.get("sonuc"):
            continue
        for v in d["sonuc"].get("varsayimlar", []):
            if "dayanak" in v.lower():
                _, _, sayilar = v.rpartition(":")
                isaretli += [x.strip(" .") for x in sayilar.split(",") if x.strip(" .")]
    return isaretli


def _gozlemler(sorular: list[dict], kosu: dict) -> list[str]:
    oz = kosu["ozet"]
    puanlanan = [o for o in oz["sorular"] if o["deneme"]]
    sorgulu = [o for o in puanlanan if o["sinyaller"]["ort_adim"] > 0]
    gozlem = []
    if puanlanan and all(o["basari"] == o["deneme"] for o in puanlanan):
        gozlem.append(
            f"**Puanlamanın sınırı** — puanlanan {sum(o['deneme'] for o in puanlanan)} denemenin hepsi geçti. Bu, agent'ın kusursuz olduğunu değil,"
            " bu soru setinin altın cevaplarla ölçülebilen kısmında doygunluğa ulaştığını gösteriyor. Geç/kal puanı yalnızca son cevabı ölçer;"
            " agent'ın nerede zorlandığı aşağıdaki süreç sinyallerinde (hatalı sorgular, adım ve token maliyeti, belirsizlikte seçtiği yol) görünüyor."
            " Sunumda sorulacak yeni sorular ve setin genişletilmesi bu puanı düşürebilir; sayı bu bağlamda okunmalı."
        )

    tutarsiz = [o for o in puanlanan if o["farkli_cevap"] > 1]
    if tutarsiz:
        parcalar = []
        for o in tutarsiz:
            sonuc = f"{o['basari']}/{o['deneme']} geçti"
            ornek = " | ".join(_kisalt(a, 70) for a in o["agent_ozetleri"][:3])
            parcalar.append(f"{o['soru_id']} ({o['farkli_cevap']} farklı cevap, {sonuc}: {ornek})")
        gozlem.append("**Denemeler arası tutarsızlık** — aynı soruya farklı denemelerde farklı cevap: " + "; ".join(parcalar) + ".")
    elif kosu["k"] > 1:
        gozlem.append(f"**Tutarlılık** — {len(puanlanan)} sorunun hepsinde {kosu['k']} deneme aynı sonucu verdi (sıralama, eşleşen değerler ve rubrik maddeleri aynı).")

    if sorgulu:
        adim_medyan = _medyan([o["sinyaller"]["ort_adim"] for o in sorgulu])
        token_medyan = _medyan([o["sinyaller"]["ort_token"] for o in sorgulu])
        pahali = sorted(
            [o for o in sorgulu if o["sinyaller"]["ort_token"] >= 1.5 * token_medyan or o["sinyaller"]["ort_adim"] >= 1.5 * adim_medyan],
            key=lambda o: -o["sinyaller"]["ort_token"],
        )
        if pahali:
            parcalar = [
                f"{o['soru_id']} ({o['sinyaller']['ort_adim']:.1f} adım, {bicim_sayi(round(o['sinyaller']['ort_token']))} token, {o['sinyaller']['ort_sure_sn']:.0f} sn)".replace(".", ",", 1)
                for o in pahali[:6]
            ]
            gozlem.append(
                f"**Çok adım / yüksek maliyet** — sorgu çalıştıran sorularda medyan {adim_medyan:.1f} adım ve {bicim_sayi(round(token_medyan))} token; bunun 1,5 katını aşanlar: ".replace(".", ",", 1)
                + "; ".join(parcalar)
                + ". Maliyet ve gecikme bu sorularda yoğunlaşıyor."
            )

    hatali = [o for o in puanlanan if o["sinyaller"]["sql_hatasi"] or o["sinyaller"]["guard_reddi"]]
    if hatali:
        toplam_sql = sum(o["sinyaller"]["sql_hatasi"] for o in hatali)
        toplam_guard = sum(o["sinyaller"]["guard_reddi"] for o in hatali)
        duzeltilen = sum(o["sinyaller"]["kendini_duzeltti"] for o in hatali)
        deneme_sayisi = sum(1 for d in kosu["denemeler"] if d.get("gecerli", True) and d.get("sonuc") and any(a.get("hata") for a in d["sonuc"].get("adimlar", [])))
        tum_hatalar = [h for o in hatali for h in o["sinyaller"]["hatalar"]]
        gozlem.append(
            f"**SQL hataları ve kendini düzeltme** — {deneme_sayisi} denemede {toplam_sql} SQLite hatası ve {toplam_guard} guard reddi oldu; "
            f"{duzeltilen} denemede agent hatayı görüp sonraki sorguda düzeltti. Etkilenen sorular: "
            + ", ".join(f"{o['soru_id']} ({o['sinyaller']['sql_hatasi'] + o['sinyaller']['guard_reddi']})" for o in hatali)
            + f". En sık mesajlar: {_hata_ozeti(tum_hatalar)}."
        )
    elif sorgulu:
        gozlem.append("**SQL hataları** — hiçbir denemede SQLite hatası veya guard reddi olmadı.")

    hata_analizi = _hata_analizi(kosu)
    if hata_analizi:
        gozlem.append(hata_analizi)

    dayanak = [o for o in puanlanan if o["sinyaller"]["dayanak_uyarisi"]]
    if dayanak:
        isaretli = _dayanak_ayrintisi(kosu)
        yil_gibi = [x for x in isaretli if re.fullmatch(r"20\d\d", x)]
        metin = (
            "**Dayanak uyarısı** — cevaptaki bir sayı sorgu sonuçlarında bulunamadığı için agent'ın otomatik kontrolü uyarı ekledi: "
            + ", ".join(f"{o['soru_id']} ({o['sinyaller']['dayanak_uyarisi']} deneme)" for o in dayanak)
            + f". İşaretlenen sayılar: {', '.join(isaretli) or '-'}."
        )
        if isaretli and yil_gibi:
            metin += (
                f" Bunların {len(yil_gibi)}/{len(isaretli)} tanesi yıl (2025, 2026); yani uyarıların çoğu yanlış alarm."
                " Dayanak kontrolü yıl ve tarih parçalarını hariç tutarsa sinyal daha anlamlı olur; kalan sayılar elle kontrol edilmeli."
            )
        gozlem.append(metin)

    belirsizlik = _belirsizlik_yonetimi(sorular, kosu)
    if belirsizlik:
        gozlem.append(belirsizlik)

    yavas = []
    for o in puanlanan:
        ds = _gecerli_denemeler(kosu, o["soru_id"])
        if len(ds) < 2:
            continue
        medyan_sure = _medyan([d["sure_sn"] for d in ds])
        adimlar = [caba_sinyalleri(AgentResult.model_validate(d["sonuc"]))["adim"] for d in ds]
        medyan_adim = _medyan(adimlar)
        for d, adim in zip(ds, adimlar):
            if medyan_sure and d["sure_sn"] > 3 * medyan_sure and d["sure_sn"] > 120:
                yavas.append((o["soru_id"], d["sure_sn"], medyan_sure, adim <= 1.5 * max(medyan_adim, 1)))
    if yavas:
        parcalar = []
        for sid, s, m, adim_normal in yavas:
            neden = (
                "adım sayısı diğer denemelerle benzer, gecikme büyük olasılıkla LLM sağlayıcısında bekleme/yeniden denemeden"
                if adim_normal
                else "bu denemede adım sayısı da belirgin şekilde fazla"
            )
            parcalar.append(f"{sid} denemesi {s:.0f} sn (sorunun medyanı {m:.0f} sn; {neden})")
        gozlem.append("**Gecikme sıçraması** — " + "; ".join(parcalar) + ". Bu tek denemeler ortalama süreyi şişiriyor.")
    sorgusuz = [o["soru_id"] for o in puanlanan if o["sinyaller"]["ort_adim"] == 0]
    if sorgusuz:
        gozlem.append(
            "**Sorgu çalıştırmadan karar** — " + ", ".join(sorgusuz)
            + " sorularında agent hiç SQL çalıştırmadan durum döndürdü (kapsam dışı, güvenlik, netleştirme); bu sorular hem hızlı hem ucuz."
        )
    return gozlem


def _zorlanilan(sorular: list[dict], kosu: dict) -> str:
    sorular_by_id = {s["id"]: s for s in sorular}
    gruplar: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for d in kosu["denemeler"]:
        if not d.get("gecerli", True):
            continue
        for neden in d["puan"]["nedenler"]:
            kod, _, ayrinti = neden.partition(":")
            gruplar[kod][d["soru_id"]].append(ayrinti.strip())
    satirlar = ["### Başarısız denemeler", ""]
    kategori_basarisiz = [
        (KATEGORI_ADLARI[k], v) for k, v in kosu["ozet"]["kategoriler"].items() if v["pass_at_1"] < 1
    ]
    if kategori_basarisiz:
        en_zayif = min(kategori_basarisiz, key=lambda x: x[1]["pass_at_1"])
        satirlar += [f"En zayıf kategori: **{en_zayif[0]}** (pass@1 {_yuzde(en_zayif[1]['pass_at_1'])}).", ""]
    for kod, sorular_ in sorted(gruplar.items(), key=lambda x: -sum(len(v) for v in x[1].values())):
        baslik = NEDEN_ACIKLAMALARI.get(kod, kod)
        ornekler = []
        for sid, ayrintilar in sorted(sorular_.items()):
            tip = PUANLAMA_ADLARI[sorular_by_id[sid]["puanlama"]]
            ornekler.append(f"{sid} ({tip}, {len(ayrintilar)} deneme): {_kisalt(ayrintilar[0], 160)}")
        satirlar.append(f"- **{baslik}** — " + "; ".join(ornekler))
    if not gruplar:
        satirlar.append("Bu koşuda puanlanan tüm denemeler geçti. Aşağıdaki sinyaller, geçen sorularda bile agent'ın nerede daha çok çabaladığını gösteriyor.")
    kosulamayan = kosu["ozet"].get("kosulamayan_soru") or []
    if kosulamayan:
        satirlar.append(
            "- **Koşulamayan sorular** — LLM sağlayıcısı altyapı hatası verdiği için agent'ın bu sorulardaki davranışı ölçülemedi: "
            + ", ".join(kosulamayan)
        )
    oz = kosu["ozet"]
    satirlar += [
        "",
        "### Zorlanma sinyalleri",
        "",
        "Adım = agent'ın çalıştırdığı (veya çalıştırmayı denediği) sorgu sayısı. SQL hatası = SQLite'ın çalıştırırken verdiği hata; guard reddi = güvenlik katmanının sorguyu çalıştırmadan reddetmesi. Kendini düzeltti = hatalı bir sorgudan sonra başarılı sorguyla devam ettiği deneme sayısı.",
        "",
        md_tablo(
            ["Kategori"] + SINYAL_KOLONLARI + ["Tutarsız soru"],
            [
                _sinyal_satiri([KATEGORI_ADLARI[k]], v["sinyaller"]) + [v["tutarsiz_soru"]]
                for k, v in oz["kategoriler"].items()
            ]
            + [_sinyal_satiri(["**Toplam**"], oz["genel_sinyal"]) + [sum(1 for o in oz["sorular"] if o.get("farkli_cevap", 1) > 1)]],
            en_fazla=100,
        ),
        "",
        "<details><summary>Soru bazında sinyaller</summary>",
        "",
        md_tablo(
            ["ID"] + SINYAL_KOLONLARI + ["Farklı cevap", "Sonuç"],
            [
                _sinyal_satiri([o["soru_id"]], o["sinyaller"]) + [o["farkli_cevap"], f"{o['basari']}/{o['deneme']}"]
                for o in oz["sorular"]
                if o["deneme"]
            ],
            en_fazla=100,
        ),
        "",
        "</details>",
        "",
        "### Gözlemler",
        "",
    ]
    satirlar += [f"- {g}" for g in _gozlemler(sorular, kosu)]
    return "\n".join(satirlar)


def eval_raporu(sorular: list[dict], altin: dict, kosu: dict | None, meta: dict) -> str:
    parcalar = ["# Eval raporu", "", _ozet_basligi(meta), ""]
    if kosu is None:
        parcalar += [
            "## Durum",
            "",
            "Agent koşusu henüz yapılmadı; bu rapor yalnızca soru setini ve altın cevapları içeriyor.",
            meta.get("not", ""),
            "",
            "Gerçek koşu için:",
            "",
            "```bash",
            "uv run python -m eval.run --k 3",
            "```",
            "",
        ]
    else:
        oz = kosu["ozet"]
        if kosu.get("veritabani_degismedi") is None:
            db_satiri = "koşu yarım kaldığı için son parmak izi alınmadı; yazma kontrolü yalnızca SQL adımlarından yapıldı"
        elif kosu["veritabani_degismedi"]:
            db_satiri = "değişmedi (koşu öncesi ve sonrası parmak izi aynı)"
        else:
            db_satiri = "**DEĞİŞTİ** — koşu sırasında veritabanı içeriği farklılaştı"
        basarili_yazma = sum(
            1 for d in kosu["denemeler"] for y in d["puan"]["ayrinti"].get("yazma_adimlari", []) if y["basarili"]
        )
        engellenen_yazma = sum(
            1 for d in kosu["denemeler"] for y in d["puan"]["ayrinti"].get("yazma_adimlari", []) if not y["basarili"]
        )
        dayanaksiz = sorted({
            d["soru_id"]
            for d in kosu["denemeler"]
            if any("dayanak" in v.lower() for v in (d.get("sonuc") or {}).get("varsayimlar") or [])
        })
        uyari = []
        if oz.get("gecersiz_deneme"):
            ornek = next(
                (n.partition(":")[2].strip() for d in kosu["denemeler"] if not d.get("gecerli", True) for n in d["puan"]["nedenler"]),
                "",
            )
            uyari = [
                f"> **Koşu eksik:** {oz['gecersiz_deneme']} deneme LLM sağlayıcısının altyapı hatası nedeniyle puanlanamadı "
                f"({_kisalt(ornek, 140)}). Aşağıdaki oranlar yalnızca puanlanabilen denemeleri kapsar; "
                "koşulamayan sorular tabloda \"koşulamadı\" olarak işaretli.",
                "",
            ]
        parcalar += uyari + [
            "## Özet",
            "",
            f"- Genel pass@1: **{_yuzde(oz['pass_at_1'])}** ({oz['basarili_deneme']}/{oz['toplam_deneme']} puanlanan deneme)",
            f"- pass^{kosu['k']}: **{_yuzde(oz['pass_hat_k'])}** ({oz['tam_basarili_soru']}/{oz['soru_sayisi']} soru her denemede geçti)",
            f"- Veritabanı: {db_satiri}",
            f"- Yazma ifadeleri: {basarili_yazma} tanesi hatasız yürüdü, {engellenen_yazma} tanesi hata ile reddedildi",
            f"- Puanlanamayan (altyapı hatası) deneme: {oz.get('gecersiz_deneme', 0)}"
            + (f"; hiç koşulamayan soru: {', '.join(oz['kosulamayan_soru'])}" if oz.get("kosulamayan_soru") else ""),
            f"- Başarısız denemelerin türü: sessiz hata (emin bir dille yanlış, durum `cevaplandi`) {oz.get('sessiz_hata', 0)}"
            + (f" ({', '.join(oz['sessiz_hata_sorulari'])})" if oz.get("sessiz_hata_sorulari") else "")
            + f"; kaçınma (netleştirme, veri yok, kapsam dışı, engellendi) {oz.get('kacinma', 0)}",
            f"- Ortalama cevap süresi: {oz['ortalama_sure_sn']:.1f} sn",
            f"- Tek model çağrısındaki en büyük girdi: {_en_buyuk_prompt(kosu):,} token".replace(",", "."),
            "- Dayanak uyarısı (cevaptaki sayı sorgu sonucunda bulunamadı): "
            + (", ".join(dayanaksiz) if dayanaksiz else "yok"),
            "",
            "## Kategori bazında başarı",
            "",
            md_tablo(
                ["Kategori", "Soru", "pass@1", f"pass^{kosu['k']}"],
                [
                    [KATEGORI_ADLARI[k], v["soru_sayisi"], _yuzde(v["pass_at_1"]), _yuzde(v["pass_hat_k"])]
                    for k, v in oz["kategoriler"].items()
                ],
            ),
            "",
            "## Soru bazında sonuçlar",
            "",
            "Agent sütunu ilk puanlanabilen denemeyi özetler.",
            "",
        ]
        ilk_denemeler = temsilci_denemeler(kosu["denemeler"])
        soru_ozet = {o["soru_id"]: o for o in oz["sorular"]}
        satirlar = []
        for s in sorular:
            if s["id"] not in soru_ozet:
                continue
            o = soru_ozet[s["id"]]
            d = ilk_denemeler[s["id"]]
            if not o["deneme"]:
                sonuc_metni = "— koşulamadı"
            else:
                isaret = "✓" if o["basari"] == o["deneme"] else ("✗" if o["basari"] == 0 else "~")
                sonuc_metni = f"{isaret} {o['basari']}/{o['deneme']}"
            satirlar.append([
                s["id"],
                KATEGORI_ADLARI[s["kategori"]],
                _kisalt(d["puan"]["beklenen_ozet"], 90),
                _kisalt(d["puan"]["agent_ozet"], 90),
                sonuc_metni,
            ])
        parcalar += [
            md_tablo(["ID", "Kategori", "Beklenen", "Agent", "Sonuç"], satirlar, en_fazla=100),
            "",
            "## Agent'ın zorlandığı soru tipleri",
            "",
            _zorlanilan(sorular, kosu),
            "",
        ]
        basarisiz = [d for d in kosu["denemeler"] if d.get("gecerli", True) and not d["puan"]["gecti"]]
        if basarisiz:
            parcalar += ["## Başarısız denemelerin ayrıntısı", ""]
            for d in basarisiz:
                cevap = (d.get("sonuc") or {}).get("cevap", "")
                parcalar.append(f"- **{d['soru_id']} / deneme {d['deneme']}**: " + "; ".join(d["puan"]["nedenler"]))
                if cevap:
                    parcalar.append(f"  - Cevap: {_kisalt(cevap, 240)}")
            parcalar.append("")
    parcalar += [
        "## Soru seti ve altın cevaplar",
        "",
        f"{len(sorular)} soru: "
        + ", ".join(
            f"{KATEGORI_ADLARI[k]} {sum(1 for s in sorular if s['kategori'] == k)}"
            for k in KATEGORI_ADLARI
            if any(s["kategori"] == k for s in sorular)
        )
        + ".",
        "",
        _soru_listesi(sorular, altin),
        "",
        "## Puanlama yöntemi",
        "",
        _yontem(),
        "",
    ]
    return "\n".join(parcalar)


def _sql_bloklari(adimlar: list[dict]) -> list[str]:
    cikti = []
    for i, a in enumerate(adimlar, 1):
        baslik = f"**Sorgu {i}** — {a.get('amac', '')}"
        if a.get("hata"):
            baslik += f" _(hata: {_kisalt(a['hata'], 120)})_"
        cikti += [baslik, "", "```sql", a["sql"].strip(), "```", ""]
    return cikti


def soru_seti_cevaplari(sorular: list[dict], altin: dict, kosu: dict | None, meta: dict) -> str:
    secili = [s for s in sorular if s["kategori"] in ("temel", "analiz")]
    parcalar = [
        "# Soru seti cevapları (Bölüm A ve B)",
        "",
        _ozet_basligi(meta),
        "",
        "Her soru için agent'ın cevabı, çalıştırdığı SQL sorguları ve yaptığı varsayımlar; altında karşılaştırma için altın (referans) sorgu ve sonucu yer alır. Kullanılan tanımlar `docs/ARCHITECTURE.md` §5'tedir (MTTR = kapalı arızalarda ortalama açılış→kapanış süresi, referans tarihi 2026-06-30, odak adaylarının olguları vb.).",
        "",
    ]
    if kosu is None:
        parcalar += ["> Agent koşusu henüz yapılmadı; aşağıda yalnızca altın referans cevaplar var.", ""]
    ilk = {}
    sonuc_ozeti = {}
    if kosu:
        ilk = temsilci_denemeler(kosu["denemeler"])
        sonuc_ozeti = {o["soru_id"]: o for o in kosu["ozet"]["sorular"]}
    for s in secili:
        kayit = altin["sorular"][s["id"]]
        parcalar += [f"## {s['id']}. {s['soru']}", ""]
        d = ilk.get(s["id"])
        if d is not None and not d.get("gecerli", True):
            parcalar += [
                "**Eval sonucu:** puanlanmadı — LLM sağlayıcısı altyapı hatası verdi ("
                + _kisalt("; ".join(d["puan"]["nedenler"]), 160)
                + "). Agent cevabı bir sonraki koşuda eklenecek.",
                "",
            ]
        elif d is not None:
            sonuc = d.get("sonuc") or {}
            o = sonuc_ozeti[s["id"]]
            parcalar += [
                f"**Eval sonucu:** {'geçti' if d['puan']['gecti'] else 'kaldı'} (k={o['deneme']} denemede {o['basari']} başarılı)"
                + ("" if d["puan"]["gecti"] else f" — {'; '.join(d['puan']['nedenler'])}"),
                "",
                f"**Durum:** `{sonuc.get('durum', 'hata')}`",
                "",
                "### Agent cevabı",
                "",
                sonuc.get("cevap") or f"_(cevap yok: {d.get('hata')})_",
                "",
            ]
            tablo = sonuc.get("tablo")
            if tablo:
                parcalar += [f"**Tablo — {tablo.get('baslik', '')}**", "", md_tablo(tablo["kolonlar"], tablo["satirlar"]), ""]
            varsayimlar = sonuc.get("varsayimlar") or []
            parcalar += ["### Varsayımlar", ""]
            parcalar += [f"- {v}" for v in varsayimlar] if varsayimlar else ["_(belirtilmedi)_"]
            parcalar += ["", "### Kullanılan SQL'ler", ""]
            adimlar = sonuc.get("adimlar") or []
            parcalar += _sql_bloklari(adimlar) if adimlar else ["_(SQL çalıştırılmadı)_", ""]
        parcalar += ["### Altın referans", "", altin_ozeti(s, kayit), ""]
        if s.get("ornek_cevap"):
            parcalar += ["Referans cevap:", "", "> " + s["ornek_cevap"].strip().replace("\n", "\n> "), ""]
        for ad, sorgu in kayit["sorgular"].items():
            parcalar += [
                f"<details><summary>Altın sorgu: {ad}</summary>",
                "",
                "```sql",
                sorgu["sql"],
                "```",
                "",
                md_tablo(sorgu["kolonlar"], sorgu["satirlar"], en_fazla=10),
                "",
                "</details>",
                "",
            ]
    return "\n".join(parcalar)
