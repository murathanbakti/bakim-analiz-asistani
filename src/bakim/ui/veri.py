"""Kenar çubuğunda gösterilen veri kapsamı ve veri kalitesi özetleri."""

from dataclasses import dataclass, field

from bakim.db import connect_readonly

SORUN_ETIKETLERI = {
    "mukerrer": "Mükerrer iş emri",
    "zaman_tutarsiz": "Kapanış < müdahale başlangıcı",
    "durus_pencere_asimi": "Duruş, açık kalma süresini aşıyor",
    "ariza_kodu_eksik": "Arıza kodu boş",
    "ekip_yazim": "Ekip adı yazım farkı",
}

SORUN_ELE_ALIS = {
    "mukerrer": "Analizden çıkarıldı",
    "zaman_tutarsiz": "Süre metriklerinden çıkarıldı",
    "durus_pencere_asimi": "İşaretlendi, tutuldu",
    "ariza_kodu_eksik": "Tahmin bekleniyor",
    "ekip_yazim": "Normalize edildi",
}


@dataclass
class VeriOzeti:
    meta: dict[str, str] = field(default_factory=dict)
    kalite: list[tuple[str, int]] = field(default_factory=list)
    is_emri_sayisi: int = 0
    ekipman_sayisi: int = 0
    tahmin_sayisi: int | None = None
    hata: str | None = None


def tarih_tr(deger: str | None) -> str:
    """ISO tarihini GG.AA.YYYY biçimine çevirir."""
    if not deger or len(deger) < 10 or deger[4] != "-":
        return deger or "—"
    return f"{deger[8:10]}.{deger[5:7]}.{deger[0:4]}"


def veri_ozeti_getir() -> VeriOzeti:
    """`meta`, `v_veri_kalitesi` ve temel sayıları salt okunur bağlantıyla okur."""
    try:
        conn = connect_readonly()
    except FileNotFoundError as exc:
        return VeriOzeti(hata=str(exc))
    try:
        meta = {k: v for k, v in conn.execute("SELECT anahtar, deger FROM meta")}
        kalite = [
            (sorun, int(adet))
            for sorun, adet in conn.execute(
                "SELECT sorun, COUNT(*) FROM v_veri_kalitesi GROUP BY sorun ORDER BY COUNT(*) DESC"
            )
        ]
        is_emri = conn.execute("SELECT COUNT(*) FROM v_is_emirleri").fetchone()[0]
        ekipman = conn.execute("SELECT COUNT(*) FROM v_ekipman").fetchone()[0]
        try:
            tahmin = conn.execute(
                "SELECT COUNT(*) FROM v_is_emirleri WHERE ariza_kodu_kaynagi = 'tahmin'"
            ).fetchone()[0]
        except Exception:
            tahmin = None
        return VeriOzeti(
            meta=meta, kalite=kalite, is_emri_sayisi=is_emri, ekipman_sayisi=ekipman, tahmin_sayisi=tahmin
        )
    except Exception as exc:
        return VeriOzeti(hata=f"Veri özeti okunamadı: {exc}")
    finally:
        conn.close()


def ele_alis(sorun: str, ozet: VeriOzeti) -> str:
    """Sorunun nasıl ele alındığını, varsa güncel tahmin sayısıyla yazar."""
    if sorun == "ariza_kodu_eksik" and ozet.tahmin_sayisi:
        return f"{ozet.tahmin_sayisi} kayıt tahminle tamamlandı (ayrı kolon)"
    return SORUN_ELE_ALIS.get(sorun, "")
