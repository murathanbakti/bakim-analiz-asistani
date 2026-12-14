"""Komut satırı arayüzü.

    uv run bakim "Sıcak Haddehane'de 2025'te en çok duruşa yol açan 5 ekipman?"
    uv run bakim            # etkileşimli mod
    uv run bakim --json "soru"
"""

import argparse
import sys

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from bakim.contracts import AgentResult, QueryStep, SonucTablosu

DURUM_RENKLERI = {
    "cevaplandi": "green",
    "kapsam_disi": "yellow",
    "veri_yok": "yellow",
    "engellendi": "red",
    "netlestirme_gerekli": "cyan",
    "hata": "red",
}

EKRAN_MAX_SATIR = 15


def _hucre_metni(deger) -> str:
    if deger is None:
        return "—"
    if isinstance(deger, float):
        return f"{deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if isinstance(deger, int):
        return f"{deger:,}".replace(",", ".")
    return str(deger)


def _rich_tablo(baslik: str, kolonlar: list[str], satirlar: list[list]) -> Table:
    tablo = Table(title=baslik, title_justify="left", show_lines=False, header_style="bold")
    for kolon in kolonlar:
        tablo.add_column(kolon)
    for satir in satirlar[:EKRAN_MAX_SATIR]:
        tablo.add_row(*(_hucre_metni(h) for h in satir))
    if len(satirlar) > EKRAN_MAX_SATIR:
        tablo.caption = f"… {len(satirlar) - EKRAN_MAX_SATIR} satır daha"
    return tablo


def _adim_paneli(no: int, adim: QueryStep) -> Panel:
    parcalar = [Syntax(adim.sql or "-", "sql", word_wrap=True, theme="ansi_dark")]
    if adim.hata:
        parcalar.append(Text(f"Hata: {adim.hata}", style="red"))
    else:
        parcalar.append(Text(f"{adim.satir_sayisi} satır · {adim.sure_ms or 0:.0f} ms", style="dim"))
        if adim.kolonlar and adim.satirlar:
            parcalar.append(_rich_tablo("", adim.kolonlar, adim.satirlar[:5]))
    return Panel(Group(*parcalar), title=f"Sorgu {no}: {adim.amac}", title_align="left", border_style="blue")


def sonucu_yazdir(sonuc: AgentResult, console: Console, adimlari_goster: bool = True) -> None:
    """AgentResult'ı terminale okunur biçimde basar."""
    renk = DURUM_RENKLERI.get(sonuc.durum, "white")
    console.print(
        Panel(
            Markdown(sonuc.cevap),
            title=f"[bold]{sonuc.soru}[/bold]",
            subtitle=f"[{renk}]durum: {sonuc.durum}[/{renk}]",
            border_style=renk,
        )
    )
    if sonuc.tablo:
        tablo: SonucTablosu = sonuc.tablo
        console.print(_rich_tablo(tablo.baslik, tablo.kolonlar, tablo.satirlar))
    if sonuc.varsayimlar:
        console.print("[bold]Varsayımlar[/bold]")
        for varsayim in sonuc.varsayimlar:
            console.print(f"  • {varsayim}")
    if adimlari_goster and sonuc.adimlar:
        console.print(f"[bold]SQL adımları ({len(sonuc.adimlar)})[/bold]")
        for no, adim in enumerate(sonuc.adimlar, start=1):
            console.print(_adim_paneli(no, adim))
    token = sonuc.token_kullanimi.get("total_tokens")
    alt_bilgi = f"model: {sonuc.model or '-'} · süre: {sonuc.sure_sn:.1f} sn"
    if token:
        alt_bilgi += f" · token: {token:,}".replace(",", ".")
    console.print(alt_bilgi, style="dim")


def _tek_soru(soru: str, console: Console, json_cikti: bool, adimlari_goster: bool) -> AgentResult:
    from bakim.agent import answer

    if json_cikti:
        sonuc = answer(soru)
        print(sonuc.model_dump_json(indent=2))
        return sonuc
    with console.status("Düşünüyor ve sorgu çalıştırıyor…"):
        sonuc = answer(soru)
    sonucu_yazdir(sonuc, console, adimlari_goster)
    return sonuc


def _etkilesimli(console: Console, adimlari_goster: bool) -> None:
    from bakim.agent import answer

    console.print(
        Panel(
            "Bakım verisi hakkında Türkçe soru sorun. Çıkmak için [bold]q[/bold], "
            "konuşmayı sıfırlamak için [bold]yeni[/bold] yazın.",
            title="Bakım Analiz Asistanı",
            border_style="cyan",
        )
    )
    gecmis: list[dict] = []
    while True:
        try:
            soru = console.input("[bold cyan]Soru> [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print()
            break
        if not soru:
            continue
        if soru.lower() in {"q", "çık", "cik", "exit", "quit"}:
            break
        if soru.lower() == "yeni":
            gecmis = []
            console.print("Konuşma sıfırlandı.", style="dim")
            continue
        with console.status("Düşünüyor ve sorgu çalıştırıyor…"):
            sonuc = answer(soru, gecmis)
        sonucu_yazdir(sonuc, console, adimlari_goster)
        gecmis += [{"role": "user", "content": soru}, {"role": "assistant", "content": sonuc.cevap}]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bakim", description="Bakım verisi üzerinde Türkçe soru-cevap asistanı")
    parser.add_argument("soru", nargs="*", help="Soru; verilmezse etkileşimli mod açılır")
    parser.add_argument("--json", action="store_true", help="Sonucu AgentResult JSON olarak yazdır")
    parser.add_argument("--sql-gizle", action="store_true", help="SQL adımlarını gösterme")
    argumanlar = parser.parse_args(argv)

    console = Console()
    adimlari_goster = not argumanlar.sql_gizle
    if argumanlar.soru:
        sonuc = _tek_soru(" ".join(argumanlar.soru), console, argumanlar.json, adimlari_goster)
        return 1 if sonuc.durum == "hata" else 0
    _etkilesimli(console, adimlari_goster)
    return 0


if __name__ == "__main__":
    sys.exit(main())
