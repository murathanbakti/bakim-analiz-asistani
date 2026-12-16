"""Kontrol sonucunu Markdown rapora ve rich ile terminale yazar."""

from pathlib import Path

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table

from bakim.veri_kalitesi import gecmis
from bakim.veri_kalitesi.gecmis import yuzde
from bakim.veri_kalitesi.motor import KontrolSonucu

SIDDET_ETIKETI = {"karantina": "Karantina", "isaretle": "İşaretle", "otomatik_duzelt": "Otomatik düzelt"}
SIDDET_RENGI = {"karantina": "red", "isaretle": "yellow", "otomatik_duzelt": "cyan"}
DURUM_ETIKETI = {"acik": "Açık", "serbest": "Serbest bırakıldı", "reddedildi": "Reddedildi"}
TREND_KURALLARI = ["mukerrer_icerik", "zaman_tutarsiz", "ariza_kodu_bos", "ekip_yazimi"]
LISTE_SINIRI = 40


def _md_tablo(basliklar: list[str], satirlar: list[list]) -> list[str]:
    temiz = [[("" if h is None else str(h)).replace("|", "/") for h in s] for s in satirlar]
    return [
        "| " + " | ".join(basliklar) + " |",
        "|" + "|".join("---" for _ in basliklar) + "|",
        *("| " + " | ".join(s) + " |" for s in temiz),
    ]


def _sinirla(satirlar: list, sinir: int = LISTE_SINIRI) -> tuple[list, str | None]:
    if len(satirlar) <= sinir:
        return satirlar, None
    return satirlar[:sinir], f"... ve {len(satirlar) - sinir} kayıt daha (tamamı koşu geçmişinde)."


def ozet_satirlari(sonuc: KontrolSonucu) -> list[tuple[str, str]]:
    n = sonuc.satir_sayilari
    dislanan = sonuc.dislanan()
    return [
        ("İş emri", f"{n['is_emirleri']:,}".replace(",", ".")),
        ("Parça kullanım satırı", f"{n['parca_kullanim']:,}".replace(",", ".")),
        ("Karantinada (analize girmez)", f"{len(dislanan)} iş emri, {len(sonuc.dislanan('parca_kullanim'))} parça satırı"),
        ("Analize giren iş emri", f"{sonuc.analize_giren():,}".replace(",", ".")),
        ("İşaretli kayıt (analize girer)", str(sonuc.isaretli_kayit_sayisi())),
        ("Otomatik / elle düzeltme", f"{sum(d.kaynak == 'otomatik' for d in sonuc.duzeltmeler)} / "
                                     f"{sum(d.kaynak == 'elle' for d in sonuc.duzeltmeler)}"),
        ("Arıza kodu: tahminle tamamlanan", str(sonuc.tahminle_tamamlanan)),
        ("İnsan onayı kuyruğu", str(len(sonuc.onay_kuyrugu))),
        ("Alarm", str(len(sonuc.alarmlar))),
    ]


def markdown(sonuc: KontrolSonucu, gecmis_yolu: Path | None = None) -> str:
    """Raporu Markdown metni olarak üretir."""
    s = [
        "# Veri kalitesi raporu",
        "",
        f"- Koşu: `{sonuc.kosu_id}`",
        f"- Zaman: {sonuc.zaman}",
        f"- Kapsam: **{sonuc.kapsam}** (`{sonuc.kaynak}`)",
        f"- Kural kataloğu: v{sonuc.katalog.versiyon} (`{sonuc.katalog.ozet}`), {len(sonuc.katalog.kurallar)} kural",
        "",
        "Ham veri değiştirilmez. Otomatik düzeltmeler ve karantina kararları ayrı tablolarda tutulur; "
        "view katmanı bunları uygular.",
        "",
        "## Özet",
        "",
        *_md_tablo(["Ölçü", "Değer"], [list(r) for r in ozet_satirlari(sonuc)]),
        "",
        "## Alarmlar",
        "",
    ]
    if sonuc.alarmlar:
        s += _md_tablo(["Kural", "Tür", "Mesaj"], [[a["kural_id"].replace("*", "birden çok kural"), a["tur"], a["mesaj"]] for a in sonuc.alarmlar])
    else:
        s.append("Alarm yok.")
    s += ["", "## Kural bazında sonuçlar", ""]
    s += _md_tablo(
        ["Kural", "Şiddet", "İhlal", "Oran", "Açıklama", "Ele alış"],
        [
            [f"`{k.kural.id}`", SIDDET_ETIKETI[k.kural.siddet], k.ihlal, yuzde(k.oran), k.kural.aciklama, k.kural.ele_alis]
            for k in sonuc.kural_sonuclari
        ],
    )
    s += ["", "## Karantina listesi", ""]
    if sonuc.karantina:
        liste, not_ = _sinirla(sonuc.karantina)
        s += _md_tablo(
            ["Tablo", "Kayıt", "Satır", "Kurallar", "Detay", "Durum"],
            [[k.tablo, k.kayit_id, k.satir, ", ".join(k.kurallar), k.detay, DURUM_ETIKETI[k.durum]] for k in liste],
        )
        if not_:
            s += ["", not_]
    else:
        s.append("Karantinada kayıt yok.")
    s += ["", "## Düzeltme denetim kaydı", ""]
    if sonuc.duzeltmeler:
        liste, not_ = _sinirla(sonuc.duzeltmeler)
        s += _md_tablo(
            ["Kayıt", "Satır", "Kolon", "Orijinal", "Düzeltilmiş", "Kaynak", "Kural / karar veren"],
            [[d.kayit_id, d.satir, d.kolon, repr(d.eski_deger), d.yeni_deger, d.kaynak, d.kural_id or d.karar_veren]
             for d in liste],
        )
        if not_:
            s += ["", not_]
    else:
        s.append("Düzeltme yok.")
    s += [
        "",
        "## İnsan onayı kuyruğu (arıza kodu)",
        "",
        "Tahmin yalnızca modelin oyları oybirliğiyle aynı kodu verdiyse ve ekip ile bilinen ifade kontrollerinden "
        f"geçtiyse insan onayı olmadan kabul edilir. Bu koşulu sağlayan {sonuc.tahminle_tamamlanan} tahmin "
        "`ariza_kodu_tamamlanmis` kolonunda kaynak `tahmin` olarak kullanılır; diğerleri aşağıdaki kuyrukta onay bekler.",
        "",
    ]
    if sonuc.onay_kuyrugu:
        liste, not_ = _sinirla(sonuc.onay_kuyrugu)
        s += _md_tablo(
            ["Kayıt", "Ekipman", "Not", "Tahmin", "Güven", "Durum"],
            [[o.kayit_id, o.ekipman_id, o.aciklama, o.tahmin_edilen_kod, o.guven_skoru, o.durum] for o in liste],
        )
        if not_:
            s += ["", not_]
    else:
        s.append("Kuyruk boş.")
    if gecmis_yolu:
        kosular = gecmis.trend(gecmis_yolu, TREND_KURALLARI)
        if kosular:
            s += ["", "## Kalite trendi (son koşular)", ""]
            s += _md_tablo(
                ["Koşu", "Kapsam", "İş emri", "Karantina", "İşaretli", *TREND_KURALLARI],
                [
                    [k["kosu_id"], k["kapsam"], k["is_emri_sayisi"], k["karantina"], k["isaretli"],
                     *(yuzde(k["oranlar"].get(r, 0.0)) for r in TREND_KURALLARI)]
                    for k in kosular
                ],
            )
    return "\n".join(s) + "\n"


def rapor_yaz(sonuc: KontrolSonucu, yol: Path, gecmis_yolu: Path | None = None) -> Path:
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(markdown(sonuc, gecmis_yolu), encoding="utf-8")
    return Path(yol)


def konsola_yaz(sonuc: KontrolSonucu, console: Console | None = None) -> None:
    """Sunumda okunaklı terminal çıktısı: özet, alarmlar, kurallar, karantina, düzeltmeler, onay kuyruğu."""
    console = console or Console()
    baslik = f"[bold]Veri kalitesi kontrolü[/bold]  ·  {sonuc.kapsam}  ·  {sonuc.kaynak}\n[dim]{sonuc.kosu_id}[/dim]"
    console.print(Panel(baslik, expand=False))

    ozet = Table(show_header=False, box=None)
    for ad, deger in ozet_satirlari(sonuc):
        ozet.add_row(ad, f"[bold]{deger}[/bold]")
    console.print(ozet)

    for a in sonuc.alarmlar:
        konu = "" if a["kural_id"] == "*" else f"{a['kural_id']}: "
        console.print(f"[bold red]ALARM[/bold red] {escape('[' + a['tur'] + ']')} {escape(konu + a['mesaj'])}")

    kurallar = Table(title="Kural bazında ihlaller", title_justify="left")
    for kolon in ("Kural", "Şiddet", "İhlal", "Oran", "Ele alış"):
        kurallar.add_column(kolon, justify="right" if kolon in ("İhlal", "Oran") else "left")
    for k in sonuc.kural_sonuclari:
        if k.ihlal == 0:
            continue
        renk = SIDDET_RENGI[k.kural.siddet]
        kurallar.add_row(k.kural.id, f"[{renk}]{SIDDET_ETIKETI[k.kural.siddet]}[/{renk}]", str(k.ihlal),
                         yuzde(k.oran), k.kural.ele_alis)
    sifir = sum(1 for k in sonuc.kural_sonuclari if k.ihlal == 0)
    kurallar.caption = f"İhlal çıkmayan {sifir} kural gösterilmedi"
    console.print(kurallar)

    if sonuc.karantina:
        t = Table(title="Karantina", title_justify="left", header_style="red")
        for kolon in ("Kayıt", "Satır", "Kurallar", "Detay", "Durum"):
            t.add_column(kolon)
        for k in sonuc.karantina[:LISTE_SINIRI]:
            t.add_row(str(k.kayit_id), str(k.satir), ", ".join(k.kurallar), k.detay, DURUM_ETIKETI[k.durum])
        console.print(t)

    if sonuc.duzeltmeler:
        t = Table(title="Otomatik düzeltme denetim kaydı", title_justify="left", header_style="cyan")
        for kolon in ("Kayıt", "Kolon", "Orijinal", "Düzeltilmiş", "Kaynak"):
            t.add_column(kolon)
        for d in sonuc.duzeltmeler[:15]:
            t.add_row(str(d.kayit_id), d.kolon, repr(d.eski_deger), d.yeni_deger, d.kaynak)
        if len(sonuc.duzeltmeler) > 15:
            t.caption = f"... ve {len(sonuc.duzeltmeler) - 15} düzeltme daha"
        console.print(t)

    if sonuc.onay_kuyrugu:
        t = Table(title="İnsan onayı kuyruğu (arıza kodu)", title_justify="left", header_style="yellow")
        for kolon in ("Kayıt", "Ekipman", "Not", "Tahmin", "Güven", "Durum"):
            t.add_column(kolon)
        for o in sonuc.onay_kuyrugu[:LISTE_SINIRI]:
            t.add_row(o.kayit_id, str(o.ekipman_id), str(o.aciklama), str(o.tahmin_edilen_kod or "—"),
                      "—" if o.guven_skoru is None else f"{o.guven_skoru:.2f}", o.durum)
        console.print(t)
