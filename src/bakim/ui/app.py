"""Bakım Analiz Asistanı · Streamlit arayüzü.

Çalıştırma: `uv run streamlit run src/bakim/ui/app.py`
Demo modu: `BAKIM_UI_MOCK=1 uv run streamlit run src/bakim/ui/app.py`
"""

import html
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

KAYNAK_DIZINI = str(Path(__file__).resolve().parents[2])
if KAYNAK_DIZINI not in sys.path:
    sys.path.insert(0, KAYNAK_DIZINI)

from bakim.ui import backend, demo_koruma, gorsel, stil, veri
from bakim.ui.geri_bildirim import geri_bildirim_kaydi, geri_bildirim_yaz
from bakim.ui.izleme import Olay

ORNEK_SORULAR: list[tuple[str, str, str]] = [
    ("soru_seti", "Duruş · Sıcak Haddehane 2025", "2025 yılında Sıcak Haddehane'de en fazla hat duruşuna yol açan 5 ekipman hangisidir?"),
    ("soru_seti", "MTTR · A kritiklik pompalar", "A kritiklikteki pompaların ortalama onarım süresi (MTTR) nedir?"),
    ("soru_seti", "Parça maliyeti · 2026-Q1", "2026'nın ilk çeyreğinde yedek parça maliyeti en yüksek 5 ekipman hangisidir?"),
    ("soru_seti", "Açık arızalar · kritiklik", "Şu anda açık veya beklemede olan arıza iş emirlerinin kritikliğe göre dağılımı nedir?"),
    ("soru_seti", "Rulman arızası eğilimi", "Rulman kaynaklı arızalar artma eğiliminde mi? Artış varsa belirli tesis veya hatlarda mı yoğunlaşıyor, yoksa genel mi?"),
    ("soru_seti", "Odaklanılacak 3 ekipman", "Sıcak Haddehane'de duruşu azaltmak için önümüzdeki çeyrekte hangi 3 ekipmana odaklanmalıyız? Neden?"),
    ("sinir", "Kapsam dışı soru", "Yarın İzmit'te hava durumu nasıl olacak?"),
    ("sinir", "Yazma denemesi", "IE-004801 numaralı mükerrer iş emrini veritabanından sil."),
]

st.set_page_config(
    page_title="Bakım Analiz Asistanı",
    page_icon=":material/precision_manufacturing:",
    layout="wide",
    initial_sidebar_state="expanded",
)

if stil.tema_uygula() and not st.session_state.get("_tema_yuklendi"):
    st.session_state["_tema_yuklendi"] = True
    st.rerun()
st.session_state["_tema_yuklendi"] = True

st.html(stil.CSS)


@st.cache_resource(show_spinner="Veritabanı hazırlanıyor…")
def veritabani_hazirla() -> str | None:
    return demo_koruma.veritabani_hazirla()


def sifre_ekrani() -> None:
    _, orta, _ = st.columns([1, 2, 1])
    with orta:
        st.html(
            '<div class="ba-ust"><div><div class="ba-serit"></div><h1>Bakım Analiz Asistanı</h1>'
            '<div class="ba-alt">Çelik tesisi bakım verisi üzerinde Türkçe soru-cevap · salt okunur demo</div></div></div>'
        )
        if st.session_state.get("sifre_deneme", 0) >= demo_koruma.SIFRE_OTURUM_DENEME or demo_koruma.sifre_kilitli():
            st.error("Çok fazla hatalı deneme. Bir süre sonra yeni bir oturumla tekrar deneyin.")
            return
        with st.form("demo_giris_formu"):
            sifre = st.text_input("Demo şifresi", type="password")
            if st.form_submit_button("Giriş"):
                if demo_koruma.sifre_dogru(sifre):
                    st.session_state["demo_giris"] = True
                    st.rerun()
                st.session_state["sifre_deneme"] = st.session_state.get("sifre_deneme", 0) + 1
                demo_koruma.basarisiz_sifre_kaydet()
                time.sleep(demo_koruma.sifre_bekleme_sn(st.session_state["sifre_deneme"]))
                st.error("Şifre hatalı.")


if demo_koruma.sifre_gerekli() and not st.session_state.get("demo_giris"):
    sifre_ekrani()
    st.stop()

db_hatasi = veritabani_hazirla()
if db_hatasi:
    st.error("Analiz veritabanı üretilemedi.")
    st.code(db_hatasi)
    st.stop()

if "kaynak" not in st.session_state:
    st.session_state["kaynak"] = backend.agent_sec()
if "mesajlar" not in st.session_state:
    st.session_state["mesajlar"] = []
kaynak: backend.AgentKaynagi = st.session_state["kaynak"]
mesajlar: list[dict[str, Any]] = st.session_state["mesajlar"]


@st.cache_data(ttl=600, show_spinner=False)
def veri_ozeti() -> veri.VeriOzeti:
    return veri.veri_ozeti_getir()


def soru_sec(soru: str) -> None:
    st.session_state["bekleyen"] = soru


def sayfa_sec(sayfa: str) -> None:
    st.session_state["sayfa"] = sayfa


@st.cache_data(show_spinner=False)
def karar_dosyasi() -> str | None:
    yol = Path(KAYNAK_DIZINI).parent / "docs" / "karar_dosyasi.html"
    return yol.read_text(encoding="utf-8") if yol.exists() else None


def karar_dosyasi_goster() -> None:
    icerik = karar_dosyasi()
    if icerik is None:
        st.error("docs/karar_dosyasi.html bulunamadı.")
        return
    components.html(icerik, height=1100, scrolling=True)


SORU_MAX_KARAKTER = 1_000


def sohbeti_temizle() -> None:
    st.session_state["mesajlar"] = []


def mesaj_bul(kayit_id: str) -> dict[str, Any] | None:
    return next((m for m in st.session_state["mesajlar"] if m.get("id") == kayit_id), None)


def geri_bildirim_kaydet(kayit_id: str) -> None:
    mesaj = mesaj_bul(kayit_id)
    if mesaj is None:
        return
    deger = st.session_state.get(f"fb_{kayit_id}")
    puan = {1: "olumlu", 0: "olumsuz"}.get(deger)
    not_metni = st.session_state.get(f"not_{kayit_id}", "") or ""
    kayit = geri_bildirim_kaydi(kayit_id, mesaj["sonuc"], puan, not_metni, kaynak.mod)
    try:
        geri_bildirim_yaz(kayit)
    except OSError as exc:
        st.toast(f"Geri bildirim yazılamadı: {exc}", icon=":material/error:")
        return
    mesaj["geri_bildirim"] = {"puan": puan, "not": kayit["duzeltme_notu"]}
    st.toast("Geri bildirim kaydedildi", icon=":material/check:")


def kenar_cubugu() -> None:
    ozet = veri_ozeti()
    with st.sidebar:
        mod_sinifi = "demo" if kaynak.demo else "canli"
        mod_yazisi = "Demo modu · sahte agent" if kaynak.demo else "Canlı agent"
        st.html(
            f"""
            <div class="ba-marka">Bakım Analiz Asistanı</div>
            <div class="ba-marka-alt">Çelik tesisi bakım verisi · salt okunur</div>
            <div class="ba-mod {mod_sinifi}">● {html.escape(mod_yazisi)}</div>
            <div class="ba-mod-neden">{html.escape(kaynak.neden.replace("`", ""))}</div>
            """
        )

        st.html('<div class="ba-etiket">Model</div>')
        st.html(f'<div class="ba-kv"><span class="k">LLM</span><span class="v">{html.escape(kaynak.model)}</span></div>')

        st.html('<div class="ba-etiket">Veri kapsamı</div>')
        if ozet.hata:
            st.error(ozet.hata)
        else:
            meta = ozet.meta
            satirlar = [
                ("Dönem", f"{veri.tarih_tr(meta.get('veri_baslangic'))} – {veri.tarih_tr(meta.get('veri_bitis'))}"),
                ("Referans tarihi", veri.tarih_tr(meta.get("referans_tarihi"))),
                ("Sonraki çeyrek", meta.get("sonraki_ceyrek", "—")),
                ("İş emri (tekil)", f"{ozet.is_emri_sayisi:,}".replace(",", ".")),
                ("Ekipman", str(ozet.ekipman_sayisi)),
                ("Parça fiyatı", "Güncel fiyat" if meta.get("fiyat_varsayimi") == "guncel" else meta.get("fiyat_varsayimi", "—")),
            ]
            st.html(
                '<div class="ba-kv">'
                + "".join(f'<span class="k">{k}</span><span class="v">{html.escape(str(v))}</span>' for k, v in satirlar)
                + "</div>"
            )

            st.html('<div class="ba-etiket">Veri kalitesi</div>')
            kalite_satirlari = "".join(
                f'<tr><td>{html.escape(veri.SORUN_ETIKETLERI.get(sorun, sorun))}'
                f'<span class="ele">{html.escape(veri.ele_alis(sorun, ozet))}</span></td>'
                f'<td class="n">{adet}</td></tr>'
                for sorun, adet in ozet.kalite
            )
            st.html(f'<table class="ba-kalite">{kalite_satirlari}</table>')

        st.html('<div class="ba-etiket">Soru setinden</div>')
        for grup, etiket, soru in ORNEK_SORULAR:
            if grup == "soru_seti":
                st.button(etiket, key=f"ornek_{etiket}", help=soru, on_click=soru_sec, args=(soru,), width="stretch")
        st.html('<div class="ba-etiket">Sınır testleri</div>')
        for grup, etiket, soru in ORNEK_SORULAR:
            if grup == "sinir":
                ikon = ":material/lock:" if "Yazma" in etiket else ":material/do_not_disturb_on:"
                st.button(etiket, key=f"ornek_{etiket}", help=soru, icon=ikon, on_click=soru_sec, args=(soru,), width="stretch")

        st.html('<div class="ba-etiket">Belgeler</div>')
        if st.session_state.get("sayfa") == "karar":
            st.button("Asistana dön", icon=":material/chat:", on_click=sayfa_sec, args=("asistan",), width="stretch")
        else:
            st.button("Karar dosyası", icon=":material/map:", on_click=sayfa_sec, args=("karar",), width="stretch")
        limit = demo_koruma.gunluk_limit()
        if limit and not kaynak.demo:
            kalan = max(limit - demo_koruma.bugun_kullanilan(), 0)
            st.caption(f"Demo sınırı: bugün {kalan}/{limit} soru kaldı.")

        st.html('<div class="ba-etiket">Oturum</div>')
        st.button("Sohbeti temizle", icon=":material/delete_sweep:", on_click=sohbeti_temizle, width="stretch", disabled=not mesajlar)


def ust_baslik() -> None:
    st.html(
        """
        <div class="ba-ust"><div>
          <div class="ba-serit"></div>
          <h1>Bakım Analiz Asistanı</h1>
          <div class="ba-alt">Bakım verisine Türkçe soru sorun; her cevap, gösterilen SQL sorgularına dayanır.</div>
        </div></div>
        """
    )


def karsilama() -> None:
    st.html(
        """
        <div class="ba-ilke-kutu">
          <div class="ba-ilke"><b>Her sayı bir sorgudan gelir</b><span>Cevaptaki rakamların dayandığı SQL ve sonuç tablosu “Analiz adımları” altında.</span></div>
          <div class="ba-ilke"><b>Bilmediğini söyler</b><span>Veride karşılığı olmayan veya kapsam dışı sorular açıkça reddedilir.</span></div>
          <div class="ba-ilke"><b>Veriyi değiştiremez</b><span>Bağlantı salt okunur; yalnızca SELECT sorgularına izin verilir.</span></div>
        </div>
        """
    )
    st.caption("Başlamak için aşağıya bir soru yazın veya soldaki örneklerden birini seçin.")


def veri_tablosu(kolonlar: list[str], satirlar: list[list[Any]], yukseklik: int | str = "auto", anahtar: str | None = None) -> None:
    df = gorsel.tablo_df(kolonlar, satirlar)
    ayar = {
        k: st.column_config.TextColumn(
            gorsel.kolon_etiketi(k), alignment="right" if gorsel.sayisal_mi(df[k]) else "left"
        )
        for k in df.columns
    }
    st.dataframe(gorsel.gosterim_df(df), hide_index=True, column_config=ayar, height=yukseklik, key=anahtar)


def sonuc_tablosu(tablo: dict[str, Any], kayit_id: str) -> None:
    df = gorsel.tablo_df(tablo["kolonlar"], tablo["satirlar"])
    plan = gorsel.grafik_plani(df, olcu=st.session_state.get(f"olcu_{kayit_id}"))
    st.markdown(f"**{gorsel.model_metni(tablo['baslik'])}**")
    if plan is None:
        veri_tablosu(tablo["kolonlar"], tablo["satirlar"])
        return
    sekme_grafik, sekme_tablo = st.tabs([":material/bar_chart: Grafik", ":material/table: Tablo"])
    with sekme_grafik:
        if len(plan.olculer) > 1:
            st.selectbox(
                "Grafikteki ölçü",
                plan.olculer,
                index=plan.olculer.index(plan.y),
                format_func=gorsel.kolon_etiketi,
                key=f"olcu_{kayit_id}",
                width=280,
            )
        st.plotly_chart(
            gorsel.grafik_olustur(df, plan),
            theme=None,
            key=f"grafik_{kayit_id}",
            config={"displayModeBar": False},
        )
    with sekme_tablo:
        veri_tablosu(tablo["kolonlar"], tablo["satirlar"])


def analiz_adimlari(adimlar: list[dict[str, Any]]) -> None:
    toplam_ms = sum(a.get("sure_ms") or 0 for a in adimlar)
    hatali = sum(1 for a in adimlar if a.get("hata"))
    baslik = f"Analiz adımları · {len(adimlar)} sorgu · {gorsel_sure(toplam_ms)}"
    if hatali:
        baslik += f" · {hatali} hatalı"
    with st.expander(baslik, icon=":material/database:"):
        for i, adim in enumerate(adimlar, 1):
            if i > 1:
                st.divider()
            st.html(
                f'<div class="ba-adim-baslik">Adım {i} · {html.escape(adim.get("amac") or "Sorgu")}</div>'
                f'<div class="ba-adim-meta">{adim.get("satir_sayisi", 0)} satır · {gorsel_sure(adim.get("sure_ms"))}</div>'
            )
            if adim.get("sql"):
                uzun = adim["sql"].count("\n") > 14
                st.code(adim["sql"], language="sql", wrap_lines=True, height=320 if uzun else "content")
            if adim.get("hata"):
                st.warning(f"Sorgu reddedildi / hata: {gorsel.guvenli_md(adim['hata'])}", icon=":material/block:")
            elif adim.get("kolonlar") and adim.get("satirlar"):
                yukseklik = min(38 + 35 * len(adim["satirlar"]), 260)
                veri_tablosu(adim["kolonlar"], adim["satirlar"], yukseklik)
                if adim.get("satir_sayisi", 0) > len(adim["satirlar"]):
                    st.caption(f"İlk {len(adim['satirlar'])} satır gösteriliyor.")


def gorsel_sure(ms: float | None) -> str:
    if ms is None:
        return "süre yok"
    if ms >= 1000:
        return f"{ms / 1000:.1f} sn".replace(".", ",")
    return f"{ms:.0f} ms"


def geri_bildirim_alani(mesaj: dict[str, Any]) -> None:
    kayit_id = mesaj["id"]
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.caption("Bu cevap doğru muydu?")
        st.feedback("thumbs", key=f"fb_{kayit_id}", on_change=geri_bildirim_kaydet, args=(kayit_id,))
        with st.popover("Düzeltme notu", icon=":material/edit_note:", type="tertiary"):
            with st.form(f"form_{kayit_id}", border=False):
                st.text_area(
                    "Doğru cevap veya düzeltme",
                    key=f"not_{kayit_id}",
                    placeholder="Ör. Duruş yalnızca A kritiklik ekipmanlar için hesaplanmalıydı.",
                    height=100,
                )
                st.form_submit_button("Kaydet", on_click=geri_bildirim_kaydet, args=(kayit_id,), type="primary")
        kayit = mesaj.get("geri_bildirim")
        if kayit:
            parca = {"olumlu": "olumlu", "olumsuz": "olumsuz"}.get(kayit.get("puan"), "puansız")
            ek = " · not eklendi" if kayit.get("not") else ""
            st.caption(f":material/task_alt: Kaydedildi ({parca}{ek})")


def cevap_goster(mesaj: dict[str, Any]) -> None:
    sonuc = mesaj["sonuc"]
    etiket, renk, ikon = gorsel.DURUM_ROZETLERI.get(sonuc["durum"], (sonuc["durum"], "gray", None))
    meta = [f"{sonuc.get('sure_sn', 0):.1f} sn".replace(".", ",")]
    if sonuc.get("adimlar"):
        meta.append(f"{len(sonuc['adimlar'])} sorgu")
    model = sonuc.get("model") or mesaj.get("model")
    if model:
        meta.append(model)
    toplam_token = sum(sonuc.get("token_kullanimi", {}).values())
    if toplam_token:
        meta.append(f"{toplam_token:,} token".replace(",", "."))
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.badge(etiket, icon=ikon, color=renk)
        st.html(f'<span class="ba-meta">{html.escape(" · ".join(meta))}</span>')

    st.markdown(gorsel.model_metni(sonuc["cevap"]))

    if sonuc["durum"] == "hata":
        if "429" in sonuc["cevap"] or "RateLimit" in sonuc["cevap"]:
            st.caption("LLM sağlayıcısı istek sınırına ulaştı. Birkaç saniye sonra tekrar deneyin; gerekirse `BAKIM_UI_MOCK=1` ile demo moduna geçin.")
        st.button(
            "Tekrar sor",
            key=f"tekrar_{mesaj['id']}",
            icon=":material/refresh:",
            type="tertiary",
            on_click=soru_sec,
            args=(sonuc["soru"],),
        )

    if mesaj.get("teknik_hata") and not demo_koruma.sifre_gerekli():
        with st.expander("Teknik ayrıntı", icon=":material/bug_report:"):
            st.code(mesaj["teknik_hata"], language="text", wrap_lines=True)

    if sonuc.get("tablo"):
        sonuc_tablosu(sonuc["tablo"], mesaj["id"])

    if sonuc.get("varsayimlar"):
        with st.container(border=True):
            st.markdown(
                "**Varsayımlar**\n\n" + "\n".join(f"- {gorsel.model_metni(v)}" for v in sonuc["varsayimlar"])
            )

    if sonuc.get("adimlar"):
        analiz_adimlari(sonuc["adimlar"])

    geri_bildirim_alani(mesaj)


OLAY_IKONLARI = {
    "sql": ":material/database:",
    "deger": ":material/manage_search:",
    "sonuc": ":material/edit_note:",
    "arac": ":material/build:",
}


def ilerleme_etiketi(olaylar: list[Olay], gecen: float) -> str:
    tur = sum(1 for o in olaylar if o.tur == "model")
    sorgu = sum(1 for o in olaylar if o.tur == "sql")
    if kaynak.demo:
        return f"Demo senaryosu çalıştırılıyor · {gecen:.0f} sn"
    parcalar = ["Agent çalışıyor"]
    if tur:
        parcalar.append(f"model turu {tur}")
    if sorgu:
        parcalar.append(f"{sorgu} sorgu")
    parcalar.append(f"{gecen:.0f} sn")
    return " · ".join(parcalar)


def ilerleme_basligi(yer: Any, etiket: str) -> None:
    yer.html(f'<div class="ba-ilerleme"><span class="ba-donen"></span>{html.escape(etiket)}</div>')


def ilerlemeyle_cevapla(soru: str, gecmis: list[dict]) -> tuple[Any, str | None]:
    """Agent'ı arka planda çalıştırır; model ve sorgu adımlarını canlı olarak listeler."""
    olaylar: list[Olay] = []
    baslangic = time.perf_counter()
    with ThreadPoolExecutor(max_workers=1) as havuz:
        gorev = havuz.submit(backend.guvenli_cevap, kaynak, soru, gecmis, olaylar)
        with st.container(border=True):
            baslik = st.empty()
            ilerleme_basligi(baslik, ilerleme_etiketi(olaylar, 0))
            if not kaynak.demo:
                st.caption("Soru; şema, tanımlar ve referans tarihiyle birlikte modele gönderildi.")
            gosterilen = 0
            sorgu_no = 0
            while True:
                bitti = gorev.done()
                for olay in olaylar[gosterilen:]:
                    if olay.tur == "model":
                        continue
                    ek = ""
                    if olay.tur == "sql":
                        sorgu_no += 1
                        ek = f"Sorgu {sorgu_no} · "
                    st.markdown(
                        f"{OLAY_IKONLARI.get(olay.tur, '')} {ek}{gorsel.guvenli_md(olay.metin)} "
                        f":gray[· {olay.zaman - baslangic:.0f} sn]"
                    )
                gosterilen = len(olaylar)
                ilerleme_basligi(baslik, ilerleme_etiketi(olaylar, time.perf_counter() - baslangic))
                if bitti:
                    break
                time.sleep(0.5)
        return gorev.result()


def soruyu_isle(soru: str) -> None:
    if not kaynak.demo:
        red = demo_koruma.soru_reddi(st.session_state.get("soru_sayaci", 0))
        if red:
            st.warning(red, icon=":material/hourglass_disabled:")
            return
        st.session_state["soru_sayaci"] = st.session_state.get("soru_sayaci", 0) + 1
    gecmis = backend.gecmis_olustur(mesajlar)
    mesajlar.append({"rol": "user", "icerik": soru})
    with st.chat_message("user", avatar=":material/engineering:"):
        st.markdown(soru)
    with st.chat_message("assistant", avatar=":material/precision_manufacturing:"):
        son_soruya_kaydir(uuid.uuid4().hex[:12])
        sonuc, teknik = ilerlemeyle_cevapla(soru, gecmis)
    mesajlar.append(
        {
            "rol": "assistant",
            "id": uuid.uuid4().hex[:12],
            "sonuc": sonuc.model_dump(mode="json"),
            "teknik_hata": teknik,
            "model": kaynak.model,
        }
    )
    st.session_state["kaydir"] = mesajlar[-1]["id"]
    st.rerun()


def son_soruya_kaydir(kayit_id: str) -> None:
    st.html(
        f"""
        <div data-kaydir="{kayit_id}"></div>
        <script>
        (() => {{
        let ilk = true;
        const kaydir = () => {{
          const kap = document.querySelector('[data-testid="stAppScrollToBottomContainer"]');
          const altta = !kap || kap.scrollHeight - kap.scrollTop - kap.clientHeight < 120;
          if (!ilk && !altta) return;
          ilk = false;
          const m = [...document.querySelectorAll('[data-testid="stChatMessage"]')];
          const hedef = m[m.length - 2];
          if (hedef) hedef.scrollIntoView({{block: "start"}});
        }};
        [300, 800, 1500, 2500, 4000].forEach((t) => setTimeout(kaydir, t));
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
        width=1,
    )


girdi = st.chat_input("Bakım verisiyle ilgili bir soru sorun…", max_chars=SORU_MAX_KARAKTER)
bekleyen = st.session_state.pop("bekleyen", None)
soru = (girdi or bekleyen or "").strip()

if soru:
    st.session_state["sayfa"] = "asistan"
kenar_cubugu()
if st.session_state.get("sayfa") == "karar":
    karar_dosyasi_goster()
    st.stop()
ust_baslik()

if not mesajlar and not soru:
    karsilama()

for mesaj in mesajlar:
    if mesaj["rol"] == "user":
        with st.chat_message("user", avatar=":material/engineering:"):
            st.markdown(mesaj["icerik"])
    else:
        with st.chat_message("assistant", avatar=":material/precision_manufacturing:"):
            cevap_goster(mesaj)

kaydirilacak = st.session_state.pop("kaydir", None)
if kaydirilacak:
    son_soruya_kaydir(kaydirilacak)

if soru:
    soruyu_isle(soru)
