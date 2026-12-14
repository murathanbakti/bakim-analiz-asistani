"""Agent döngüsü: model araç çağırır, araçlar çalışır, sonuçlar modele döner; `sonuc_ver` ile biter."""

import logging
import os
import time
from pathlib import Path
from typing import Any

from bakim import config
from bakim.agent import araclar
from bakim.agent.dayanak import dayanaksiz_sayilar, kaynak_sayilari
from bakim.agent.semantik import sistem_promptu
from bakim.contracts import AgentResult, QueryStep, SonucTablosu
from bakim.guard import SorguReddedildi, guvenli_baglanti
from bakim.llm import get_client, get_model, gizle, hata_aciklamasi

MAX_ADIM = config.AGENT_MAX_ADIM
GECMIS_MAX_MESAJ = 12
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


class _Oturum:
    """Tek bir soru için döngü durumunu tutar."""

    def __init__(self, soru: str, conn) -> None:
        self.soru = soru
        self.conn = conn
        self.adimlar: list[QueryStep] = []
        self.token: dict[str, int] = {}
        self.dayanak_uyarildi = False
        self.sorgusuz_uyarildi = False

    def token_ekle(self, kullanim: Any) -> None:
        if not kullanim:
            return
        for anahtar in ("prompt_tokens", "completion_tokens", "total_tokens"):
            deger = getattr(kullanim, anahtar, None)
            if isinstance(deger, int):
                self.token[anahtar] = self.token.get(anahtar, 0) + deger

    def token_asildi(self) -> bool:
        return self.token.get("total_tokens", 0) > SORU_TOKEN_BUTCESI

    def sql_calistir(self, argumanlar: dict) -> str:
        if len(self.adimlar) >= SORU_BASINA_MAX_SORGU:
            return (
                f"Hata: bir soru için en fazla {SORU_BASINA_MAX_SORGU} sorgu çalıştırılabilir. "
                "Eldeki sonuçlarla sonuc_ver aracını çağır."
            )
        sql = str(argumanlar.get("sql") or "")
        amac = str(argumanlar.get("amac") or "")
        adim = araclar.sorgu_calistir(self.conn, sql, amac)
        self.adimlar.append(adim)
        return araclar.modele_ozet(adim, len(self.adimlar))

    def ornek_degerler(self, argumanlar: dict) -> str:
        nesne = str(argumanlar.get("nesne") or "")
        kolon = str(argumanlar.get("kolon") or "")
        amac = f"Örnek değerler: {nesne}.{kolon}"
        try:
            sql = araclar.ornek_deger_sql(nesne, kolon)
        except SorguReddedildi as hata:
            adim = QueryStep(amac=amac, sql="", hata=str(hata))
            self.adimlar.append(adim)
            return araclar.modele_ozet(adim, len(self.adimlar))
        return self.sql_calistir({"sql": sql, "amac": amac})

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
                "Hiç başarılı sorgu çalıştırmadan 'cevaplandi' bildirdin. Cevabı veriyle doğrula "
                "(sql_calistir) ya da uygun durumu (veri_yok, kapsam_disi, netlestirme_gerekli) seç."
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

        tablo = self._tablo(argumanlar)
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
                if ad in ("sql_calistir", "ornek_degerler"):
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
                    elif ad == "sql_calistir" and not son_adim:
                        icerik = oturum.sql_calistir(argumanlar)
                    elif ad == "ornek_degerler" and not son_adim:
                        icerik = oturum.ornek_degerler(argumanlar)
                    else:
                        icerik = f"Hata: '{ad}' adında kullanılabilir bir araç yok."
                mesajlar.append({"role": "tool", "tool_call_id": cagri["id"], "content": icerik})
    finally:
        conn.close()

    cevap = "Agent adım sınırı içinde bir sonuca ulaşamadı."
    if son_metin:
        cevap += f" Modelin son mesajı: {son_metin}"
    return bitir(AgentResult(soru=soru, cevap=cevap, durum="hata"), oturum)
