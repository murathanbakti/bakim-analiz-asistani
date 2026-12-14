"""Sonuç tablosundan grafik seçimi, kolon etiketleri ve durum rozetleri."""

import re
from dataclasses import dataclass
from typing import Any

import pandas as pd
import plotly.graph_objects as go

SERI_RENKLERI = ["#2370cd", "#f47230", "#00b894", "#f2a600"]
YAZI_RENGI = "#1c2530"
IKINCIL_YAZI = "#5b6673"
IZGARA_RENGI = "#e3e7ec"

DURUM_ROZETLERI: dict[str, tuple[str, str, str]] = {
    "cevaplandi": ("Cevaplandı", "green", ":material/check_circle:"),
    "kapsam_disi": ("Kapsam dışı", "gray", ":material/do_not_disturb_on:"),
    "veri_yok": ("Veride karşılığı yok", "yellow", ":material/search_off:"),
    "engellendi": ("Engellendi · salt okunur", "red", ":material/lock:"),
    "netlestirme_gerekli": ("Netleştirme gerekli", "blue", ":material/help:"),
    "hata": ("Hata", "orange", ":material/error:"),
}

KELIMELER = {
    "durus": "duruş",
    "ariza": "arıza",
    "sayisi": "sayısı",
    "parca": "parça",
    "yuzde": "(%)",
    "yuzdesi": "(%)",
    "ceyrek": "çeyrek",
    "adi": "adı",
    "is": "iş",
    "planli": "planlı",
    "orani": "oranı",
    "onarim": "onarım",
    "acik": "açık",
    "yil": "yıl",
    "tl": "(TL)",
    "dk": "(dk)",
    "ort": "ort.",
    "gun": "gün",
    "sure": "süre",
    "guven": "güven",
    "ozet": "özet",
    "haric": "hariç",
    "kayit": "kayıt",
    "12ay": "12 ay",
    "son6": "son 6 ay",
    "onceki6": "önceki 6 ay",
    "h1": "H1",
    "h2": "H2",
    "q1": "Q1",
    "q2": "Q2",
    "q3": "Q3",
    "q4": "Q4",
    "degisim": "değişim",
    "artis": "artış",
    "maliyet": "maliyet",
}

GRUP_ONEKI = "donem:"
DONEM_PARCASI = re.compile(r"^(\d{4}|h[12]|q[1-4]|onceki|sonraki|ilk|son)$")

ZAMAN_ADLARI = {"ay", "ceyrek", "yil", "tarih", "donem", "hafta", "gun", "yariyil", "yil_ay", "acilis_ayi"}
ZAMAN_DEGERI = re.compile(r"^\d{4}(-(Q[1-4]|H[12]|\d{2}))?(-\d{2})?$")


def donem_gruplari(df: pd.DataFrame, olculer: list[str]) -> dict[str, list[str]]:
    """Yalnızca dönem parçasıyla ayrışan ölçüleri gruplar: h1_2025_ariza, h1_2026_ariza → ariza."""
    gruplar: dict[str, list[str]] = {}
    for kolon in olculer:
        parcalar = kolon.lower().split("_")
        donemsiz = [p for p in parcalar if not DONEM_PARCASI.match(p)]
        if len(donemsiz) == len(parcalar) or not donemsiz:
            continue
        gruplar.setdefault("_".join(donemsiz), []).append(kolon)
    return {k: v for k, v in gruplar.items() if 2 <= len(v) <= len(SERI_RENKLERI)}


TANIMLAYICI = re.compile(r"(?<![\w`])([A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+)(?![\w`])")


MD_GORSEL = re.compile(r"!\[[^\]]*\]\s*(?:\([^)]*\)|\[[^\]]*\])")
MD_BAGLANTI = re.compile(r"\[([^\]]*)\]\s*\([^)]*\)")
MD_REFERANS_TANIMI = re.compile(r"^[ \t]{0,3}\[[^\]]+\]:[ \t]*\S.*$", re.MULTILINE)
MD_OTOMATIK_BAGLANTI = re.compile(r"<((?:https?|ftp|mailto|data|javascript):[^>\s]*)>", re.IGNORECASE)
CIPLAK_ADRES = re.compile(r"(?<![\w`/])((?:https?|ftp)://[^\s`<>()]+|www\.[^\s`<>()]+)", re.IGNORECASE)


def guvenli_md(metin: str) -> str:
    """Model metnindeki görselleri kaldırır, bağlantıları düz metne, adresleri koda çevirir.

    Markdown görseli tarayıcıya dış adrese istek attırır; nota gömülü bir talimat bu yolla veri sızdırabilir.
    """
    metin = MD_GORSEL.sub("[görsel kaldırıldı]", metin or "")
    metin = MD_BAGLANTI.sub(r"\1", metin)
    metin = MD_REFERANS_TANIMI.sub("", metin)
    metin = MD_OTOMATIK_BAGLANTI.sub(r"\1", metin)
    parcalar = metin.split("`")
    for i in range(0, len(parcalar), 2):
        parcalar[i] = CIPLAK_ADRES.sub(r"`\1`", parcalar[i])
    return "`".join(parcalar)


def model_metni(metin: str) -> str:
    """Modelden gelen metni ekranda göstermeye hazırlar: önce `guvenli_md`, sonra tanımlayıcıları kodla."""
    return tanimlayicilari_kodla(guvenli_md(metin))


def tanimlayicilari_kodla(metin: str) -> str:
    """Ters tırnak dışındaki `durus_suresi_dk` gibi adları satır içi koda çevirir (markdown italiğini önler)."""
    parcalar = metin.split("`")
    for i in range(0, len(parcalar), 2):
        parcalar[i] = TANIMLAYICI.sub(r"`\1`", parcalar[i])
    return "`".join(parcalar)


def kolon_etiketi(kolon: str) -> str:
    """`toplam_durus_saat` → `Toplam duruş saat`"""
    if kolon.startswith(GRUP_ONEKI):
        return f"Dönem karşılaştırması · {kolon_etiketi(kolon[len(GRUP_ONEKI):])}"
    parcalar = [KELIMELER.get(p, p) for p in kolon.lower().split("_") if p]
    metin = " ".join(parcalar) or kolon
    ilk = metin[0]
    ilk = "İ" if ilk == "i" else ilk.upper()
    return ilk + metin[1:]


def sayi_tr(deger: Any, max_ondalik: int = 3) -> str:
    """Sayıyı Türkçe ayraçlarla yazar: 1430500 → 1.430.500, 0.836 → 0,836"""
    if deger is None or (isinstance(deger, float) and pd.isna(deger)):
        return "—"
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return str(deger)
    if float(deger).is_integer():
        metin = f"{int(deger):,}"
    else:
        metin = f"{deger:,.{max_ondalik}f}".rstrip("0").rstrip(".")
    return metin.replace(",", "_").replace(".", ",").replace("_", ".")


def gosterim_df(df: pd.DataFrame) -> pd.DataFrame:
    """Sayısal kolonları Türkçe biçimli metne çevirir (yalnızca gösterim için)."""
    kopya = df.copy()
    for kolon in kopya.columns:
        if sayisal_mi(kopya[kolon]):
            kopya[kolon] = [sayi_tr(d.item() if hasattr(d, "item") else d) for d in kopya[kolon]]
    return kopya


def tablo_df(kolonlar: list[str], satirlar: list[list[Any]]) -> pd.DataFrame:
    df = pd.DataFrame(satirlar, columns=kolonlar)
    for kolon in df.columns:
        if df[kolon].dtype == object:
            sayisal = pd.to_numeric(df[kolon], errors="coerce")
            if sayisal.notna().sum() == df[kolon].notna().sum() and df[kolon].notna().any():
                df[kolon] = sayisal
    return df


def _zaman_kolonu_mu(df: pd.DataFrame, kolon: str) -> bool:
    ad = kolon.lower()
    if ad in ZAMAN_ADLARI or "tarih" in ad or ad.endswith("_ay") or ad.endswith("_ceyrek") or ad.endswith("_yil"):
        return True
    if sayisal_mi(df[kolon]):
        return False
    degerler = df[kolon].dropna().astype(str)
    return bool(len(degerler)) and degerler.map(lambda d: bool(ZAMAN_DEGERI.match(d)) and "-" in d).all()


def sayisal_mi(seri: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(seri) and not pd.api.types.is_bool_dtype(seri)


@dataclass
class GrafikPlani:
    tur: str
    x: str
    y: str
    renk: str | None = None
    olculer: tuple[str, ...] = ()
    seriler: tuple[str, ...] = ()


def _kimlik_mi(kolon: str) -> bool:
    ad = kolon.lower()
    return ad.endswith("_id") or ad in {"id", "sira", "sorgu_no"}


def _sirali_mi(seri: pd.Series) -> bool:
    degerler = seri.dropna()
    if len(degerler) < 2 or degerler.nunique() < 2:
        return False
    return degerler.is_monotonic_decreasing or degerler.is_monotonic_increasing


def varsayilan_olcu(df: pd.DataFrame, olculer: list[str]) -> str:
    """Tablonun sıralandığı ölçüyü seçer; aynı ölçünün saat ve dakika hali varsa saati tercih eder."""
    sirali = [k for k in olculer if _sirali_mi(df[k])]
    adaylar = sirali or olculer
    saat = [k for k in adaylar if k.lower().endswith("_saat")]
    return (saat or adaylar)[0]


def _grup_disi_sirali(df: pd.DataFrame, olculer: list[str], gruplar: dict[str, list[str]]) -> list[str]:
    gruplu = {k for kolonlar in gruplar.values() for k in kolonlar}
    return [k for k in olculer if k not in gruplu and "degisim" not in k.lower() and _sirali_mi(df[k])]


def etiket_kolonu(df: pd.DataFrame, kategorik: list[str]) -> str:
    """Çubuk etiketi için okunur ad kolonunu seçer (ör. `ekipman_adi`), yoksa tekil değerli ilk kolonu."""
    adli = [k for k in kategorik if k.lower().endswith("_adi") or k.lower() in {"ad", "adi", "isim"}]
    if adli:
        return adli[0]
    kimliksiz = [k for k in kategorik if not _kimlik_mi(k)]
    tekil = [k for k in kimliksiz if df[k].nunique() == len(df)]
    return (tekil or kimliksiz or kategorik)[0]


def grafik_plani(df: pd.DataFrame, max_kategori: int = 25, olcu: str | None = None) -> GrafikPlani | None:
    """Zaman kolonu varsa çizgi, kategorik + sayısal ise yatay çubuk, aksi halde grafik yok."""
    if df is None or len(df) < 2 or df.shape[1] < 2:
        return None
    zaman = next((k for k in df.columns if _zaman_kolonu_mu(df, k)), None)
    olculer = [k for k in df.columns if k != zaman and sayisal_mi(df[k]) and not _kimlik_mi(k)]
    kategorik = [k for k in df.columns if k != zaman and not sayisal_mi(df[k])]
    if not olculer:
        return None
    gruplar = donem_gruplari(df, olculer)
    secenekler = [GRUP_ONEKI + k for k in gruplar] + olculer
    grup_disi = _grup_disi_sirali(df, olculer, gruplar)
    if olcu in secenekler:
        secili = olcu
    elif gruplar and zaman is None and not grup_disi:
        secili = GRUP_ONEKI + next(iter(gruplar))
    else:
        secili = varsayilan_olcu(df, grup_disi or olculer)
    if zaman is not None:
        gruplayici = [k for k in kategorik if not _kimlik_mi(k)]
        renk = next((k for k in gruplayici if 1 < df[k].nunique() <= len(SERI_RENKLERI)), None)
        if renk is None and any(df[k].nunique() > 1 for k in gruplayici):
            return None
        if secili.startswith(GRUP_ONEKI):
            secili = varsayilan_olcu(df, olculer)
        return GrafikPlani("cizgi", zaman, secili, renk, tuple(olculer))
    if not kategorik or len(df) > max_kategori:
        return None
    seriler = tuple(gruplar[secili[len(GRUP_ONEKI):]]) if secili.startswith(GRUP_ONEKI) else (secili,)
    return GrafikPlani("cubuk", etiket_kolonu(df, kategorik), secili, None, tuple(secenekler), seriler)


def _ortak_duzen(fig: go.Figure, yukseklik: int) -> go.Figure:
    fig.update_layout(
        height=yukseklik,
        margin=dict(l=8, r=24, t=8, b=8),
        separators=",.",
        showlegend=False,
        hoverlabel=dict(bgcolor="white", bordercolor=IZGARA_RENGI, font=dict(color=YAZI_RENGI, size=13)),
        bargap=0.35,
    )
    return fig


def grafik_olustur(df: pd.DataFrame, plan: GrafikPlani) -> go.Figure:
    """Plana göre tek eksenli, sade bir plotly grafiği üretir."""
    x_etiket, y_etiket = kolon_etiketi(plan.x), kolon_etiketi(plan.y)
    if plan.tur == "cubuk":
        kategoriler = df[plan.x].astype(str)
        seriler = plan.seriler or (plan.y,)
        fig = go.Figure()
        for i, seri in enumerate(seriler):
            seri_etiket = kolon_etiketi(seri)
            fig.add_trace(
                go.Bar(
                    x=df[seri],
                    y=kategoriler,
                    orientation="h",
                    name=seri_etiket,
                    marker=dict(color=SERI_RENKLERI[i % len(SERI_RENKLERI)], cornerradius=4),
                    texttemplate="%{x:,.4~f}",
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate=f"<b>%{{y}}</b><br>{seri_etiket}: %{{x:,.4~f}}<extra></extra>",
                )
            )
        if len(seriler) > 1:
            y_etiket = kolon_etiketi(plan.y).split(" · ", 1)[-1]
        fig.update_yaxes(autorange="reversed", title=None, showgrid=False, ticks="", ticksuffix="  ", automargin=True)
        fig.update_xaxes(
            title=dict(text=y_etiket, standoff=12, font=dict(color=IKINCIL_YAZI, size=12)),
            showgrid=True,
            gridcolor=IZGARA_RENGI,
            zeroline=False,
            rangemode="tozero",
            automargin=True,
            tickformat=",.4~f",
        )
        fig = _ortak_duzen(fig, 110 + (38 + 22 * (len(seriler) - 1)) * len(df))
        sol = min(300, 8 * int(kategoriler.str.len().max()) + 24)
        fig.update_layout(margin=dict(l=sol, r=48, t=8, b=56), font=dict(color=YAZI_RENGI, size=13))
        if len(seriler) > 1:
            fig.update_layout(
                showlegend=True,
                barmode="group",
                bargap=0.3,
                bargroupgap=0.12,
                legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None, traceorder="normal"),
                margin=dict(l=sol, r=48, t=36, b=56),
            )
        return fig
    fig = go.Figure()
    gruplar = [(None, df)] if plan.renk is None else list(df.groupby(plan.renk, sort=False))
    for i, (ad, parca) in enumerate(gruplar):
        parca = parca.sort_values(plan.x)
        fig.add_trace(
            go.Scatter(
                x=parca[plan.x].astype(str),
                y=parca[plan.y],
                mode="lines+markers",
                name=str(ad) if ad is not None else y_etiket,
                line=dict(color=SERI_RENKLERI[i % len(SERI_RENKLERI)], width=2),
                marker=dict(size=8, line=dict(color="white", width=2)),
                hovertemplate=f"<b>%{{x}}</b><br>{y_etiket}: %{{y:,.4~f}}<extra>{ad or ''}</extra>",
            )
        )
    fig.update_xaxes(title=dict(text=x_etiket, standoff=12, font=dict(color=IKINCIL_YAZI, size=12)), type="category", showgrid=False, automargin=True)
    fig.update_yaxes(
        title=dict(text=y_etiket, standoff=12, font=dict(color=IKINCIL_YAZI, size=12)),
        showgrid=True,
        gridcolor=IZGARA_RENGI,
        zeroline=False,
        rangemode="tozero",
        automargin=True,
        tickformat=",.4~f",
    )
    fig = _ortak_duzen(fig, 340)
    fig.update_layout(margin=dict(l=64, r=24, t=8, b=56), font=dict(color=YAZI_RENGI, size=13))
    if plan.renk is not None:
        fig.update_layout(showlegend=True, legend=dict(orientation="h", y=1.08, x=0, title=None))
    return fig
