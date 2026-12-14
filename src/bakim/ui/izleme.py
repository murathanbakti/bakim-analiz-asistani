"""Agent'a dokunmadan canlı ilerleme izleme: OpenAI istemcisini saran ince katman."""

import json
import time
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any


@dataclass
class Olay:
    tur: str
    metin: str
    zaman: float = field(default_factory=time.perf_counter)


def _arguman(ham: Any) -> dict[str, Any]:
    if isinstance(ham, dict):
        return ham
    try:
        deger = json.loads(ham or "{}")
    except (TypeError, ValueError):
        return {}
    return deger if isinstance(deger, dict) else {}


def arac_olayi(ad: str, argumanlar: dict[str, Any]) -> Olay | None:
    """Modelin araç çağrısını kullanıcıya gösterilecek bir ilerleme olayına çevirir."""
    if ad == "sql_calistir":
        return Olay("sql", str(argumanlar.get("amac") or "Sorgu çalıştırılıyor").strip())
    if ad == "ornek_degerler":
        nesne, kolon = argumanlar.get("nesne", ""), argumanlar.get("kolon", "")
        return Olay("deger", f"`{nesne}.{kolon}` değerlerinin yazımı kontrol ediliyor")
    if ad == "sonuc_ver":
        return Olay("sonuc", "Cevap yazılıyor, sayılar sorgu sonuçlarıyla karşılaştırılıyor")
    if ad:
        return Olay("arac", ad)
    return None


class IzlenenIstemci:
    """`client.chat.completions.create` çağrılarını gözleyip olay listesine yazar.

    Olay listesi ana Streamlit iş parçacığı tarafından okunur; yalnızca `append` kullanılır.
    """

    def __init__(self, ic: Any, olaylar: list[Olay]):
        self._ic = ic
        self._olaylar = olaylar
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._olustur))

    def __getattr__(self, ad: str) -> Any:
        return getattr(self._ic, ad)

    def _olustur(self, **parametreler: Any) -> Any:
        self._olaylar.append(Olay("model", "Model çağrısı"))
        yanit = self._ic.chat.completions.create(**parametreler)
        try:
            cagrilar = yanit.choices[0].message.tool_calls or []
        except (AttributeError, IndexError):
            cagrilar = []
        for cagri in cagrilar:
            fonksiyon = getattr(cagri, "function", None)
            olay = arac_olayi(getattr(fonksiyon, "name", ""), _arguman(getattr(fonksiyon, "arguments", None)))
            if olay is not None:
                self._olaylar.append(olay)
        return yanit
