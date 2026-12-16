"""Agent döngüsü: model araç çağırır, araçlar çalışır, sonuçlar modele döner; `sonuc_ver` ile biter."""

import logging
import os
import time
import unicodedata
from pathlib import Path
from typing import Any

from bakim import config
from bakim.agent import araclar
from bakim.agent.dayanak import dayanaksiz_sayilar, kaynak_sayilari, metinde_gecmeyen_satirlar
from bakim.agent.semantik import sistem_promptu
from bakim.contracts import AgentResult, QueryStep, SonucTablosu
from bakim.guard import guvenli_baglanti
from bakim.llm import ek_parametreler, get_client, get_model, gizle, hata_aciklamasi
from bakim.semantik import ParametreHatasi

MAX_ADIM = config.AGENT_MAX_ADIM
GECMIS_MAX_MESAJ = 12
TABLO_KONTROL_SATIR = 6
GECMIS_MAX_KARAKTER = 2_000
SORU_MAX_KARAKTER = 1_000
ADIM_BASINA_MAX_SORGU = 3
SORU_BASINA_MAX_SORGU = 12
SORU_TOKEN_BUTCESI = 200_000
VARSAYILAN_MAX_TOKENS = 8_000

gunluk = logging.getLogger(__name__)

SON_ADIM_NOTU = (
    "Adım sınırına ulaştın. Daha fazla sorgu çalıştıramazsın. Şimdiye kadarki sorgu sonuçlarıyla "
    "sonuc_ver aracını çağırarak bitir; eksik kalan kısmı cevapta açıkça belirt."
)
METIN_CEVAP_NOTU = "Cevabını düz metin olarak değil, sonuc_ver aracını çağırarak bildir."
BUTCE_NOTU = (
    "Bu soru için token bütçesi doldu. Daha fazla sorgu çalıştıramazsın. Şimdiye kadarki sorgu sonuçlarıyla "
    "sonuc_ver aracını çağırarak bitir; eksik kalan kısmı cevapta açıkça belirt."
)


def ariza_sorusu(soru: str) -> bool:
    kucuk = soru.casefold()
    return "arıza" in kucuk or "ariza" in kucuk


def ariza_filtreli(sql: str) -> bool:
    return "'arıza'" in sql.casefold()


KIRILIM_ARACLARI = ("metrik_hesapla", "artis_testi", "sql_calistir")


def kirilimsiz_odak(adim_araclari: list[str], adimlar: list[QueryStep]) -> bool:
    """Başarılı bir odak_adaylari adımından sonra hiç başarılı kırılım adımı (metrik, artış testi ya da SQL) yoksa True."""
    odak = next((i for i, (ad, a) in enumerate(zip(adim_araclari, adimlar)) if ad == "odak_adaylari" and not a.hata), None)
    if odak is None:
        return False
    return not any(ad in KIRILIM_ARACLARI and not a.hata for ad, a in zip(adim_araclari[odak + 1:], adimlar[odak + 1:]))


def kuralsiz_odak(adim_araclari: list[str], adimlar: list[QueryStep], cevap: str) -> bool:
    """Başarılı bir odak_adaylari adımı varken cevap metninde "Seçim kuralı" yazmıyorsa True."""
    odak_var = any(ad == "odak_adaylari" and not a.hata for ad, a in zip(adim_araclari, adimlar))
    sade = "".join(h for h in unicodedata.normalize("NFKD", (cevap or "").casefold()) if not unicodedata.combining(h))
    return odak_var and "secim kurali" not in sade.replace("ı", "i")


def karsilanmayan_parcalar(parcalar: Any) -> list[str] | None:
    """Karşılanmamış soru parçalarını döner; liste boş ya da biçimsizse [], hepsi karşılandıysa None."""
    if not isinstance(parcalar, list) or not parcalar:
        return []
    eksik = []
    for parca in parcalar:
        if not isinstance(parca, dict) or not str(parca.get("parca") or "").strip():
            return []
        if parca.get("karsilandi") is not True:
            eksik.append(str(parca["parca"]).strip())
    return eksik or None


class _Oturum:
    """Tek bir soru için döngü durumunu tutar."""

    def __init__(self, soru: str, conn) -> None:
        self.soru = soru
        self.conn = conn
        self.adimlar: list[QueryStep] = []
        self.token: dict[str, int] = {}
        self.dayanak_uyarildi = False
        self.sorgusuz_uyarildi = False
        self.tablo_uyarildi = False
        self.kapsam_uyarildi = False
        self.tip_uyarildi = False
        self.odak_uyarildi = False
        self.kural_uyarildi = False
        self.adim_araclari: list[str] = []

    def token_ekle(self, kullanim: Any) -> None:
        if not kullanim:
            return
        for anahtar in ("prompt_tokens", "completion_tokens", "total_tokens"):
            deger = getattr(kullanim, anahtar, None)
            if isinstance(deger, int):
                self.token[anahtar] = self.token.get(anahtar, 0) + deger
        istem = getattr(kullanim, "prompt_tokens", None)
        if isinstance(istem, int):
            self.token["en_buyuk_prompt_tokens"] = max(self.token.get("en_buyuk_prompt_tokens", 0), istem)
            self.token["model_cagrisi"] = self.token.get("model_cagrisi", 0) + 1

    def token_asildi(self) -> bool:
        return self.token.get("total_tokens", 0) > SORU_TOKEN_BUTCESI

    def veri_araci(self, ad: str, argumanlar: dict) -> str:
        """Bir veri aracını çalıştırır; ürettiği her sorguyu adım olarak kaydeder ve modele özetini döner."""
        if len(self.adimlar) + araclar.ARAC_SORGU_SAYISI.get(ad, 1) > SORU_BASINA_MAX_SORGU:
            return (
                f"Hata: bir soru için en fazla {SORU_BASINA_MAX_SORGU} sorgu çalıştırılabilir. "
                "Eldeki sonuçlarla sonuc_ver aracını çağır."
            )
        try:
            yeni = araclar.VERI_ARACLARI[ad](self.conn, argumanlar)
        except ParametreHatasi as hata:
            yeni = [QueryStep(amac=f"{ad}: parametre hatası", sql="", hata=str(hata))]
        except Exception as hata:
            gunluk.warning("%s aracı başarısız: %s", ad, gizle(f"{type(hata).__name__}: {hata}"))
            yeni = [QueryStep(amac=f"{ad}: araç hatası", sql="", hata=f"{ad} çalıştırılamadı; sql_calistir ile dene.")]
        ozetler = []
        for adim in yeni:
            self.adimlar.append(adim)
            self.adim_araclari.append(ad)
            aciklama = "" if ad == "sql_calistir" else adim.amac
            ozetler.append(araclar.modele_ozet(adim, len(self.adimlar), aciklama))
        return "\n".join(ozetler)

    def sonuc_dene(self, argumanlar: dict) -> tuple[AgentResult | None, str]:
        """sonuc_ver argümanlarını denetler. Kabul edilirse sonucu, edilmezse modele dönecek hatayı verir."""
        cevap = str(argumanlar.get("cevap") or "").strip()
        durum = str(argumanlar.get("durum") or "").strip()
        varsayimlar = [str(v) for v in (argumanlar.get("varsayimlar") or []) if str(v).strip()]

        if durum not in araclar.SONUC_DURUMLARI:
            return None, f"Geçersiz durum '{durum}'. Şunlardan biri olmalı: {', '.join(araclar.SONUC_DURUMLARI)}."
        if not cevap:
            return None, "cevap alanı boş olamaz."

        basarili = [a for a in self.adimlar if not a.hata]
        if durum == "cevaplandi" and not basarili and not self.sorgusuz_uyarildi:
            self.sorgusuz_uyarildi = True
            return None, (
                "Hiç başarılı sorgu çalıştırmadan 'cevaplandi' bildirdin. Cevabı bir veri aracıyla doğrula "
                "ya da uygun durumu (veri_yok, kapsam_disi, netlestirme_gerekli) seç."
            )

        if durum == "cevaplandi":
            kaynaklar = kaynak_sayilari((a.satirlar for a in basarili), [self.soru])
            eksikler = dayanaksiz_sayilar(cevap, kaynaklar)
            if eksikler and not self.dayanak_uyarildi:
                self.dayanak_uyarildi = True
                return None, (
                    "Dayanak kontrolü: cevaptaki şu sayılar hiçbir sorgu sonucunda bulunamadı: "
                    f"{', '.join(eksikler[:10])}. Bu değerleri SQL ile hesaplayıp sonuçtaki haliyle yaz "
                    "ya da cevaptan çıkar, sonra sonuc_ver'i tekrar çağır."
                )
            if eksikler:
                varsayimlar.append(
                    "Otomatik dayanak kontrolü: cevaptaki şu sayılar sorgu sonuçlarında birebir bulunamadı, "
                    f"elle doğrulayın: {', '.join(eksikler[:10])}."
                )

        if durum == "cevaplandi" and basarili and not self.tip_uyarildi and ariza_sorusu(self.soru):
            if not any(ariza_filtreli(a.sql) for a in basarili):
                self.tip_uyarildi = True
                return None, (
                    "Tip kontrolü: soru arızalarla ilgili ama hiçbir sorguda is_emri_tipi = 'Arıza' filtresi yok; "
                    "sonuçlar planlı ve kestirimci iş emirlerini de içeriyor olabilir. Arıza filtresiyle yeniden hesapla "
                    "(metrik_hesapla'da filtreler.is_emri_tipi = ['Arıza']) ya da filtrenin bu soruda neden gerekmediğini "
                    "varsayımlara yazıp sonuc_ver'i tekrar çağır."
                )

        if durum == "cevaplandi" and not self.odak_uyarildi and kirilimsiz_odak(self.adim_araclari, self.adimlar):
            self.odak_uyarildi = True
            return None, (
                "Odak kontrolü: odak_adaylari yalnızca ham olguları verir; ardından hiç kırılım yapılmadı. Seçtiğin adaylar "
                "için duruşu hangi arıza kodlarının sürüklediğine (metrik_hesapla, kirilim ['ekipman', 'ariza_kodu']) ve arıza "
                "sayısındaki artışın anlamlı olup olmadığına (artis_testi, metrik 'ariza_sayisi', duzey 'ekipman', grubun "
                "tamamında) bak. Cevapta 'Seçim kuralı:' ile başlayan bir cümle yaz; sonra sonuc_ver'i tekrar çağır."
            )

        if durum == "cevaplandi" and not self.kural_uyarildi and kuralsiz_odak(
                self.adim_araclari, self.adimlar, argumanlar.get("cevap", "")):
            self.kural_uyarildi = True
            return None, (
                "Kural kontrolü: odak adaylarından seçim yaptın ama cevap metninde seçimi hangi kuralla yaptığın yazmıyor. "
                "Cevaba 'Seçim kuralı:' ile başlayan bir cümle ekle (ör. hangi ölçüte göre sıraladın, artışı nasıl hesaba "
                "kattın); varsayımlar kutusu yetmez, okuyucu önce cevabı görür. Sonra sonuc_ver'i tekrar çağır."
            )

        if durum == "cevaplandi" and not self.kapsam_uyarildi:
            eksik_parcalar = karsilanmayan_parcalar(argumanlar.get("soru_parcalari"))
            if eksik_parcalar is not None:
                self.kapsam_uyarildi = True
                if not eksik_parcalar:
                    return None, (
                        "Kapsam kontrolü: soru_parcalari boş. Sorunun ayrı ayrı istediği her parçayı listele, her biri "
                        "için cevap metninde açıkça karşılanıp karşılanmadığını işaretle; eksik parçayı cevaba ekleyip "
                        "sonuc_ver'i tekrar çağır."
                    )
                return None, (
                    "Kapsam kontrolü: sorunun şu parçaları cevapta karşılanmamış: "
                    f"{'; '.join(eksik_parcalar)}. Bu parçaları sorgu sonuçlarına dayanarak cevaba ekle; veride "
                    "karşılığı yoksa bunu açıkça yaz. Sonra sonuc_ver'i tekrar çağır."
                )

        tablo = self._tablo(argumanlar)
        if durum == "cevaplandi" and tablo and 2 <= len(tablo.satirlar) <= TABLO_KONTROL_SATIR and not self.tablo_uyarildi:
            eksik_satirlar = metinde_gecmeyen_satirlar(cevap, tablo.satirlar)
            if eksik_satirlar:
                self.tablo_uyarildi = True
                return None, (
                    "Tablo kontrolü: ana tablodaki şu satırların hiçbir değeri cevap metninde geçmiyor: "
                    f"{', '.join(eksik_satirlar)}. Tablo {TABLO_KONTROL_SATIR} satır ya da daha kısaysa her satırın "
                    "ana değerini metinde sorgu sonucundaki haliyle yaz, sonra sonuc_ver'i tekrar çağır."
                )
        return AgentResult(soru=self.soru, cevap=cevap, durum=durum, varsayimlar=varsayimlar, tablo=tablo), ""

    def _tablo(self, argumanlar: dict) -> SonucTablosu | None:
        try:
            no = int(argumanlar.get("tablo_sorgu_no") or 0)
        except (TypeError, ValueError):
            return None
        if not 1 <= no <= len(self.adimlar):
            return None
        adim = self.adimlar[no - 1]
        if adim.hata or not adim.kolonlar:
            return None
        baslik = str(argumanlar.get("tablo_basligi") or "").strip() or adim.amac
        return SonucTablosu(baslik=baslik, kolonlar=adim.kolonlar, satirlar=adim.satirlar)


def _asistan_mesaji(mesaj: Any) -> dict:
    """Modelin mesajını geçmişe eklenecek sözlüğe çevirir.

    Araç çağrılarındaki sağlayıcıya özgü ek alanlar (ör. Gemini'nin thought signature'ı) korunur.
    """
    cagrilar = []
    for sira, cagri in enumerate(mesaj.tool_calls or []):
        sozluk = cagri.model_dump(exclude_none=True) if hasattr(cagri, "model_dump") else dict(cagri)
        sozluk.setdefault("type", "function")
        if not sozluk.get("id"):
            sozluk["id"] = f"cagri_{sira}"
        cagrilar.append(sozluk)
    sonuc: dict[str, Any] = {"role": "assistant", "content": mesaj.content or ""}
    if cagrilar:
        sonuc["tool_calls"] = cagrilar
    return sonuc


def _gecmis_mesajlari(gecmis: list[dict] | None) -> list[dict]:
    mesajlar = []
    for mesaj in (gecmis or [])[-GECMIS_MAX_MESAJ:]:
        rol, icerik = mesaj.get("role"), mesaj.get("content")
        if rol in ("user", "assistant") and isinstance(icerik, str) and icerik.strip():
            if len(icerik) > GECMIS_MAX_KARAKTER:
                icerik = icerik[:GECMIS_MAX_KARAKTER] + " … [kısaltıldı]"
            mesajlar.append({"role": rol, "content": icerik})
    return mesajlar


def _max_tokens() -> int:
    try:
        return int(os.getenv("LLM_MAX_TOKENS") or VARSAYILAN_MAX_TOKENS)
    except ValueError:
        return VARSAYILAN_MAX_TOKENS


def _model_cagir(client, model: str, mesajlar: list[dict], araclar_listesi: list[dict]):
    parametreler: dict[str, Any] = {
        "model": model,
        "messages": mesajlar,
        "tools": araclar_listesi,
        "max_tokens": _max_tokens(),
        **ek_parametreler(),
    }
    sicaklik = os.getenv("LLM_TEMPERATURE")
    if sicaklik:
        parametreler["temperature"] = float(sicaklik)
    return client.chat.completions.create(**parametreler)


def _teknik(hata: Exception) -> str:
    return gizle(f"{type(hata).__name__}: {hata}")[:800]


def answer(
    soru: str,
    gecmis: list[dict] | None = None,
    *,
    client=None,
    model: str | None = None,
    db_path: Path | None = None,
    max_adim: int = MAX_ADIM,
) -> AgentResult:
    """Türkçe bir soruyu bakım veritabanı üzerinden cevaplar.

    `gecmis`: önceki konuşma, [{"role": "user"|"assistant", "content": str}, ...].
    `client`, `model`, `db_path` testler ve farklı sağlayıcılar içindir; verilmezse `.env` kullanılır.
    """
    baslangic = time.perf_counter()
    soru = (soru or "").strip()
    model_adi = model or ""

    def bitir(sonuc: AgentResult, oturum: _Oturum | None) -> AgentResult:
        sonuc.soru = soru
        sonuc.model = model_adi
        sonuc.sure_sn = round(time.perf_counter() - baslangic, 2)
        if oturum is not None:
            sonuc.adimlar = oturum.adimlar
            sonuc.token_kullanimi = oturum.token
        return sonuc

    if not soru:
        return bitir(AgentResult(soru=soru, cevap="Lütfen bir soru yazın.", durum="netlestirme_gerekli"), None)
    if len(soru) > SORU_MAX_KARAKTER:
        return bitir(
            AgentResult(
                soru=soru[:SORU_MAX_KARAKTER],
                cevap=f"Soru çok uzun ({len(soru)} karakter). Lütfen en fazla {SORU_MAX_KARAKTER} karakterlik bir soru yazın.",
                durum="netlestirme_gerekli",
            ),
            None,
        )

    try:
        model_adi = model or get_model()
        client = client or get_client()
        conn = guvenli_baglanti(db_path)
        prompt = sistem_promptu(db_path)
    except Exception as hata:
        gunluk.warning("Agent başlatılamadı: %s", gizle(f"{type(hata).__name__}: {hata}"))
        return bitir(
            AgentResult(soru=soru, cevap=hata_aciklamasi(hata), durum="hata", teknik_ayrinti=_teknik(hata)), None
        )

    oturum = _Oturum(soru, conn)
    mesajlar: list[dict] = [{"role": "system", "content": prompt}, *_gecmis_mesajlari(gecmis)]
    mesajlar.append({"role": "user", "content": soru})
    son_metin = ""

    try:
        for adim_no in range(max_adim):
            butce_bitti = oturum.token_asildi()
            son_adim = adim_no == max_adim - 1 or butce_bitti
            if son_adim:
                mesajlar.append({"role": "user", "content": BUTCE_NOTU if butce_bitti else SON_ADIM_NOTU})
                oturum.dayanak_uyarildi = True
                oturum.sorgusuz_uyarildi = True
                oturum.tablo_uyarildi = True
                oturum.kapsam_uyarildi = True
                oturum.tip_uyarildi = True
                oturum.odak_uyarildi = True
                oturum.kural_uyarildi = True
            arac_listesi = [araclar.SONUC_VER] if son_adim else araclar.TUM_ARACLAR

            try:
                yanit = _model_cagir(client, model_adi, mesajlar, arac_listesi)
            except Exception as hata:
                gunluk.warning("Model çağrısı başarısız: %s", gizle(f"{type(hata).__name__}: {hata}"))
                return bitir(
                    AgentResult(soru=soru, cevap=hata_aciklamasi(hata), durum="hata", teknik_ayrinti=_teknik(hata)),
                    oturum,
                )
            oturum.token_ekle(getattr(yanit, "usage", None))
            if not yanit.choices:
                return bitir(AgentResult(soru=soru, cevap="Model boş yanıt döndü.", durum="hata"), oturum)
            mesaj = yanit.choices[0].message
            asistan = _asistan_mesaji(mesaj)
            mesajlar.append(asistan)

            if not asistan.get("tool_calls"):
                son_metin = (mesaj.content or "").strip() or son_metin
                mesajlar.append({"role": "user", "content": METIN_CEVAP_NOTU})
                continue

            sorgu_cagrisi = 0
            for cagri in asistan["tool_calls"]:
                fonksiyon = cagri.get("function", {})
                ad = fonksiyon.get("name", "")
                if ad in araclar.VERI_ARACLARI:
                    sorgu_cagrisi += 1
                if sorgu_cagrisi > ADIM_BASINA_MAX_SORGU and ad != "sonuc_ver":
                    icerik = (
                        f"Hata: bir adımda en fazla {ADIM_BASINA_MAX_SORGU} sorgu aracı çağrılabilir; bu çağrı "
                        "çalıştırılmadı. Gerekirse sonraki adımda tekrar gönder."
                    )
                    mesajlar.append({"role": "tool", "tool_call_id": cagri["id"], "content": icerik})
                    continue
                try:
                    argumanlar = araclar.arguman_coz(fonksiyon.get("arguments"))
                except ValueError as hata:
                    icerik = f"Hata: {hata} Argümanları geçerli JSON olarak tekrar gönder."
                else:
                    if ad == "sonuc_ver":
                        sonuc, icerik = oturum.sonuc_dene(argumanlar)
                        if sonuc is not None:
                            return bitir(sonuc, oturum)
                    elif ad in araclar.VERI_ARACLARI and not son_adim:
                        icerik = oturum.veri_araci(ad, argumanlar)
                    else:
                        icerik = f"Hata: '{ad}' adında kullanılabilir bir araç yok."
                mesajlar.append({"role": "tool", "tool_call_id": cagri["id"], "content": icerik})
    finally:
        conn.close()

    cevap = "Agent adım sınırı içinde bir sonuca ulaşamadı."
    if son_metin:
        cevap += f" Modelin son mesajı: {son_metin}"
    return bitir(AgentResult(soru=soru, cevap=cevap, durum="hata"), oturum)
