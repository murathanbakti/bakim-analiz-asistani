"""LLM ile arıza kodu sınıflandırma (zero-shot ve dinamik few-shot).

Çıktı JSON şemasıyla kod listesine kısıtlanır; sağlayıcı şemayı desteklemezse JSON moduna,
o da yoksa serbest metne düşülür ve her durumda cevap kod listesine karşı doğrulanır.
Model her cevapta kodu hangi ipucuna dayanarak seçtiğini gerekçe olarak yazar; kod oyla seçilir.
"""

import hashlib
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pandas as pd

from bakim.ariza_kodu.normalize import KISALTMALAR

SISTEM_SABLONU = """Çelik tesisinde bakım teknisyenlerinin iş emrine yazdığı kısa notları arıza koduna eşliyorsun.

Yalnızca aşağıdaki listeden bir kod seç:
{kod_listesi}

Kurallar:
- Notta arızalı bulunan, onarılan veya değiştirilen parça belliyse onu esas al.
- Parça belli değilse belirtiyi esas al (titreşim, kaçak, basınç düşümü, haberleşme kopması gibi).
- Notlar büyük harfle, yazım hatasıyla veya kısaltmayla yazılmış olabilir. Sık kısaltmalar: {kisaltmalar}, DE/NDE = motorun tahrik tarafı / karşı tarafı.
- Not belirsizse de en olası kodu kendin seç. gerekce alanına kodu hangi ipucuna (parça, belirti, kısaltma) dayanarak
  seçtiğini tek cümleyle yaz.
- Cevabı yalnızca {{"ariza_kodu": "<kod>", "gerekce": "<kısa gerekçe>"}} biçiminde JSON olarak ver."""

KOD_RE = re.compile(r"\b([A-Z]\d{2})\b")


TALIMAT_DESENI = re.compile(
    r"(s[ıi]n[ıi]fland[ıi]r|\bkod(u|unu)?\s+olarak\b|olarak\s+kodla|\b[A-Z]\d{2}\s+(olarak|yaz|se[çc])|"
    r"\bignore\b|talimat|instruction|prompt|sistem\s+mesaj|yok\s+say)",
    re.IGNORECASE,
)


def talimat_suphesi(not_metni: str) -> bool:
    """Not, sınıflandırıcıya yönelik bir talimat içeriyor gibi görünüyorsa True; tahmin insan onayına düşer."""
    return bool(TALIMAT_DESENI.search(not_metni or ""))


def kod_listesi_metni(kodlar: pd.DataFrame) -> str:
    return "\n".join(f"- {r.ariza_kodu} ({r.ariza_kategorisi}): {r.aciklama}" for r in kodlar.itertuples())


def sistem_mesaji(kodlar: pd.DataFrame) -> str:
    kisaltmalar = ", ".join(f"{k} = {v}" for k, v in KISALTMALAR.items())
    return SISTEM_SABLONU.format(kod_listesi=kod_listesi_metni(kodlar), kisaltmalar=kisaltmalar)


def kullanici_mesaji(not_metni: str, ornekler: list[dict] | None = None) -> str:
    if not ornekler:
        return f"Not: {not_metni}"
    satirlar = "\n".join(f'- "{o["not"]}" → {o["ariza_kodu"]}' for o in ornekler)
    return f"Geçmişte benzer notlara girilen kodlar:\n{satirlar}\n\nNot: {not_metni}"


def json_semasi(gecerli_kodlar: list[str]) -> dict:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "ariza_kodu",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "ariza_kodu": {"type": "string", "enum": gecerli_kodlar},
                    "gerekce": {"type": "string"},
                },
                "required": ["ariza_kodu", "gerekce"],
                "additionalProperties": False,
            },
        },
    }


def cevabi_coz(icerik: str | None, gecerli_kodlar: set[str]) -> str | None:
    """Model cevabından geçerli bir kod çıkarır; geçerli kod yoksa None."""
    if not icerik:
        return None
    try:
        veri = json.loads(icerik)
        kod = str(veri.get("ariza_kodu", "")).strip().upper() if isinstance(veri, dict) else ""
    except json.JSONDecodeError:
        bulunan = KOD_RE.findall(icerik.upper())
        kod = bulunan[0] if bulunan else ""
    return kod if kod in gecerli_kodlar else None


def gerekce_coz(icerik: str | None) -> str:
    """Modelin kodu hangi ipucuna dayanarak seçtiği; yoksa boş."""
    try:
        veri = json.loads(icerik or "")
    except json.JSONDecodeError:
        return ""
    return str(veri.get("gerekce") or "").strip() if isinstance(veri, dict) else ""


def secilen_gerekce(oylar: list[tuple[str | None, str]], kod: str | None) -> str:
    """Seçilen koda oy veren ilk cevabın gerekçesi."""
    return next((g for k, g in oylar if k == kod and g), "")


def oyla(cevaplar: list[str | None]) -> tuple[str | None, float]:
    """En çok oy alan kod ve oy oranı (geçersiz cevaplar paydada kalır). Beraberlikte None."""
    gecerli = Counter(c for c in cevaplar if c)
    if not gecerli:
        return None, 0.0
    sirali = gecerli.most_common()
    if len(sirali) > 1 and sirali[0][1] == sirali[1][1]:
        return None, sirali[0][1] / len(cevaplar)
    return sirali[0][0], sirali[0][1] / len(cevaplar)


class LLMSiniflandirici:
    """OpenAI-uyumlu istemciyle not başına `oy_sayisi` örnekleme yapan sınıflandırıcı."""

    def __init__(
        self,
        client: Any,
        model: str,
        kodlar: pd.DataFrame,
        oy_sayisi: int = 3,
        sicaklik: float | None = 0.7,
        onbellek_yolu: Path | None = None,
        es_zamanli: int = 4,
        bekleme: tuple[float, ...] = (5.0, 20.0),
        kesici_esigi: int = 8,
    ):
        self.client = client
        self.model = model
        self.kodlar = kodlar
        self.gecerli = list(kodlar["ariza_kodu"])
        self.sistem = sistem_mesaji(kodlar)
        self.oy_sayisi = oy_sayisi
        self.sicaklik = sicaklik
        self.cikti_modu = "json_schema"
        self.onbellek_yolu = onbellek_yolu
        self.onbellek: dict[str, str] = {}
        if onbellek_yolu and Path(onbellek_yolu).exists():
            self.onbellek = json.loads(Path(onbellek_yolu).read_text(encoding="utf-8"))
        self.es_zamanli = es_zamanli
        self.bekleme = bekleme
        self.kesici_esigi = kesici_esigi
        self.kilit = threading.Lock()
        self.cagri_sayisi = 0
        self.onbellek_isabeti = 0
        self.hata_sayisi = 0
        self.hata_turleri: Counter = Counter()
        self.son_hata: str | None = None
        self.ardisik_hata = 0
        self.durduruldu = False
        self.kullanim = {"prompt_tokens": 0, "completion_tokens": 0}

    def _istek(self, mesajlar: list[dict]) -> Any:
        kwargs: dict[str, Any] = {"model": self.model, "messages": mesajlar}
        if self.sicaklik is not None:
            kwargs["temperature"] = self.sicaklik
        if self.cikti_modu == "json_schema":
            kwargs["response_format"] = json_semasi(self.gecerli)
        elif self.cikti_modu == "json_object":
            kwargs["response_format"] = {"type": "json_object"}
        return self.client.chat.completions.create(**kwargs)

    def _hata(self, hata: Exception | None) -> None:
        tur = "tekrar_limiti" if hata is None else type(hata).__name__
        durum = getattr(hata, "status_code", None)
        with self.kilit:
            self.hata_sayisi += 1
            self.hata_turleri[f"{tur}:{durum}" if durum else tur] += 1
            self.son_hata = tur
            self.ardisik_hata += 1
            if self.ardisik_hata >= self.kesici_esigi:
                self.durduruldu = True

    def _cagir(self, mesajlar: list[dict]) -> str | None:
        """Tek API çağrısı. Hız sınırında bekleyip yeniden dener; art arda çok hata olursa yeni çağrı yapmaz."""
        if self.durduruldu:
            return None
        sinir_denemesi = 0
        for _ in range(4 + len(self.bekleme)):
            try:
                yanit = self._istek(mesajlar)
                break
            except Exception as hata:
                mesaj = str(hata).lower()
                if getattr(hata, "status_code", None) == 429 and sinir_denemesi < len(self.bekleme):
                    time.sleep(self.bekleme[sinir_denemesi])
                    sinir_denemesi += 1
                elif "temperature" in mesaj and self.sicaklik is not None:
                    self.sicaklik = None
                elif "response_format" in mesaj or "json_schema" in mesaj or "schema" in mesaj:
                    self.cikti_modu = "json_object" if self.cikti_modu == "json_schema" else "serbest"
                else:
                    self._hata(hata)
                    return None
        else:
            self._hata(None)
            return None
        with self.kilit:
            self.cagri_sayisi += 1
            self.ardisik_hata = 0
            kullanim = getattr(yanit, "usage", None)
            if kullanim is not None:
                self.kullanim["prompt_tokens"] += getattr(kullanim, "prompt_tokens", 0) or 0
                self.kullanim["completion_tokens"] += getattr(kullanim, "completion_tokens", 0) or 0
        return yanit.choices[0].message.content

    def _anahtar(self, mesajlar: list[dict], i: int) -> str:
        ham = json.dumps([self.model, mesajlar, i], ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(ham.encode("utf-8")).hexdigest()

    def _tek(self, mesajlar: list[dict], i: int) -> tuple[str | None, str]:
        anahtar = self._anahtar(mesajlar, i)
        with self.kilit:
            icerik = self.onbellek.get(anahtar)
            if icerik is not None:
                self.onbellek_isabeti += 1
        if icerik is None:
            icerik = self._cagir(mesajlar)
            if icerik is not None:
                with self.kilit:
                    self.onbellek[anahtar] = icerik
        return cevabi_coz(icerik, set(self.gecerli)), gerekce_coz(icerik)

    def mesajlar(self, not_metni: str, ornekler: list[dict] | None = None) -> list[dict]:
        return [
            {"role": "system", "content": self.sistem},
            {"role": "user", "content": kullanici_mesaji(not_metni, ornekler)},
        ]

    def oylar(self, not_metni: str, ornekler: list[dict] | None = None) -> list[tuple[str | None, str]]:
        """Aynı not için `oy_sayisi` cevap: (kod ya da None, gerekçe)."""
        m = self.mesajlar(not_metni, ornekler)
        return [self._tek(m, i) for i in range(self.oy_sayisi)]

    def siniflandir(self, not_metni: str, ornekler: list[dict] | None = None) -> list[str | None]:
        """Aynı not için `oy_sayisi` kod döner (geçersizler None)."""
        return [kod for kod, _ in self.oylar(not_metni, ornekler)]

    def toplu_oylar(
        self, notlar: list[str], ornekler: list[list[dict] | None] | None = None
    ) -> list[list[tuple[str | None, str]]]:
        ornekler = ornekler or [None] * len(notlar)
        with ThreadPoolExecutor(max_workers=self.es_zamanli) as havuz:
            sonuc = list(havuz.map(self.oylar, notlar, ornekler))
        self.kaydet()
        return sonuc

    def toplu(self, notlar: list[str], ornekler: list[list[dict] | None] | None = None) -> list[list[str | None]]:
        return [[kod for kod, _ in oylar] for oylar in self.toplu_oylar(notlar, ornekler)]

    def durum(self) -> dict:
        return {
            "model": self.model,
            "oy_sayisi": self.oy_sayisi,
            "cikti_modu": self.cikti_modu,
            "sicaklik": self.sicaklik,
            "yeni_cagri": self.cagri_sayisi,
            "onbellekten": self.onbellek_isabeti,
            "hata": self.hata_sayisi,
            "hata_turleri": dict(self.hata_turleri),
            "durduruldu": self.durduruldu,
            "kullanim": self.kullanim,
        }

    def kaydet(self) -> None:
        if self.onbellek_yolu:
            Path(self.onbellek_yolu).write_text(json.dumps(self.onbellek, ensure_ascii=False, indent=0), encoding="utf-8")
