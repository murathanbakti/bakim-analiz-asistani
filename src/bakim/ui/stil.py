"""Uygulama teması ve CSS; ayrı bir `.streamlit/config.toml` gerektirmez."""

from streamlit import config as st_config

TEMA = {
    "theme.base": "light",
    "theme.primaryColor": "#235a84",
    "theme.backgroundColor": "#f6f7f9",
    "theme.secondaryBackgroundColor": "#eceff3",
    "theme.textColor": "#1c2530",
    "theme.borderColor": "#d8dde3",
    "theme.baseRadius": "0.35rem",
    "theme.showWidgetBorder": True,
    "theme.sidebar.backgroundColor": "#18212b",
    "theme.sidebar.secondaryBackgroundColor": "#222d39",
    "theme.sidebar.textColor": "#dfe5eb",
    "theme.sidebar.borderColor": "#33404e",
    "theme.sidebar.primaryColor": "#8fbbe3",
    "client.toolbarMode": "viewer",
}


def tema_uygula() -> bool:
    """Tema ayarlarını yazar; ayar değiştiyse True döner (ilk çalıştırmada bir kez yeniden yükleme gerekir)."""
    degisti = False
    for anahtar, deger in TEMA.items():
        try:
            if st_config.get_option(anahtar) != deger:
                st_config.set_option(anahtar, deger)
                degisti = True
        except Exception:
            continue
    return degisti


CSS = """
<style>
.block-container { padding-top: 2.2rem; max-width: 1080px; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { border-right: 1px solid #2b3643; }
[data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }
.ba-ust {
  display: flex; align-items: flex-end; justify-content: space-between;
  border-bottom: 1px solid #d8dde3; padding-bottom: .8rem; margin-bottom: 1.2rem;
}
.ba-ust h1 { font-size: 1.55rem; font-weight: 650; letter-spacing: -.01em; margin: 0; padding: 0; color: #1c2530; }
.ba-ust .ba-alt { color: #5b6673; font-size: .92rem; margin-top: .2rem; }
.ba-serit { width: 36px; height: 4px; background: #e07020; border-radius: 2px; margin-bottom: .55rem; }
.ba-etiket {
  font-size: .72rem; font-weight: 600; letter-spacing: .08em; text-transform: uppercase;
  color: #8a96a3; margin: 1.1rem 0 .4rem 0;
}
.ba-marka { font-weight: 650; font-size: 1.05rem; color: #f2f5f8; line-height: 1.25; }
.ba-marka-alt { font-size: .8rem; color: #9aa6b2; margin-top: .15rem; }
.ba-mod {
  display: inline-flex; align-items: center; gap: .4rem; font-size: .8rem; font-weight: 600;
  padding: .2rem .55rem; border-radius: 4px; margin-top: .7rem;
}
.ba-mod.canli { background: rgba(46,160,90,.16); color: #7fd3a0; border: 1px solid rgba(46,160,90,.35); }
.ba-mod.demo { background: rgba(224,112,32,.16); color: #f3a76b; border: 1px solid rgba(224,112,32,.4); }
.ba-mod-neden { font-size: .75rem; color: #8a96a3; margin-top: .3rem; }
.ba-kv { display: grid; grid-template-columns: auto 1fr; gap: .25rem .8rem; font-size: .84rem; }
.ba-kv .k { color: #9aa6b2; }
.ba-kv .v { color: #e6ebf0; text-align: right; font-variant-numeric: tabular-nums; }
.ba-kalite { width: 100%; border-collapse: collapse; font-size: .8rem; }
.ba-kalite td { padding: .28rem 0; border-bottom: 1px solid #2b3643; vertical-align: top; }
.ba-kalite td.n { text-align: right; font-variant-numeric: tabular-nums; color: #e6ebf0; font-weight: 600; padding-left: .5rem; }
.ba-kalite .ele { display: block; color: #8a96a3; font-size: .72rem; }
.ba-ilke-kutu { display: grid; grid-template-columns: repeat(3, 1fr); gap: .8rem; margin: .4rem 0 1.4rem 0; }
.ba-ilke { background: #fff; border: 1px solid #d8dde3; border-radius: 6px; padding: .85rem 1rem; }
.ba-ilke b { display: block; font-size: .92rem; color: #1c2530; margin-bottom: .2rem; }
.ba-ilke span { font-size: .84rem; color: #5b6673; }
.ba-meta { font-size: .78rem; color: #6b7682; font-variant-numeric: tabular-nums; }
.ba-adim-baslik { font-weight: 600; font-size: .92rem; color: #1c2530; }
.ba-adim-meta { font-size: .78rem; color: #6b7682; font-variant-numeric: tabular-nums; }
[data-testid="stChatMessage"] { background: transparent; }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2 { font-size: 1.12rem; font-weight: 650; padding: .9rem 0 .3rem 0; }
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3,
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h4 { font-size: 1rem; font-weight: 650; padding: .7rem 0 .2rem 0; }
[data-testid="stChatMessage"] [data-testid="stHeaderActionElements"] { display: none; }
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
  justify-content: flex-start; font-size: .84rem; line-height: 1.3; padding: .45rem .7rem; min-height: 0;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] > div { justify-content: flex-start; }
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] p { text-align: left; }
.ba-ilerleme { display: flex; align-items: center; gap: .6rem; font-weight: 600; font-size: .92rem; color: #1c2530; }
.ba-donen {
  width: 14px; height: 14px; border-radius: 50%; border: 2px solid #c9d3de; border-top-color: #235a84;
  animation: ba-don .8s linear infinite; flex: none;
}
@keyframes ba-don { to { transform: rotate(360deg); } }
@media (max-width: 760px) { .ba-ilke-kutu { grid-template-columns: 1fr; } }
</style>
"""
