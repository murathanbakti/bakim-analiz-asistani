"""Kullanıcı geri bildirimini JSONL dosyasına yazan küçük kayıt katmanı."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from bakim import config

GERI_BILDIRIM_YOLU = Path(os.getenv("BAKIM_GERI_BILDIRIM_YOLU", config.ROOT / "outputs" / "geri_bildirim.jsonl"))


def geri_bildirim_kaydi(
    kayit_id: str,
    sonuc: dict[str, Any],
    puan: str | None,
    duzeltme_notu: str = "",
    mod: str = "",
) -> dict[str, Any]:
    """Bir cevap için geri bildirim kaydını oluşturur."""
    return {
        "kayit_id": kayit_id,
        "zaman": datetime.now().astimezone().isoformat(timespec="seconds"),
        "soru": sonuc.get("soru", ""),
        "cevap": sonuc.get("cevap", ""),
        "durum": sonuc.get("durum", ""),
        "puan": puan,
        "duzeltme_notu": duzeltme_notu.strip(),
        "sql": [adim.get("sql", "") for adim in sonuc.get("adimlar", [])],
        "varsayimlar": sonuc.get("varsayimlar", []),
        "model": sonuc.get("model", ""),
        "mod": mod,
    }


def geri_bildirim_yaz(kayit: dict[str, Any], yol: Path | None = None) -> Path:
    """Kaydı JSONL dosyasının sonuna ekler; aynı `kayit_id` için son satır geçerlidir."""
    hedef = Path(yol or GERI_BILDIRIM_YOLU)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    with hedef.open("a", encoding="utf-8") as dosya:
        dosya.write(json.dumps(kayit, ensure_ascii=False, default=str) + "\n")
    return hedef
