from typing import Any, Literal

from pydantic import BaseModel, Field

Durum = Literal[
    "cevaplandi",
    "kapsam_disi",
    "veri_yok",
    "engellendi",
    "netlestirme_gerekli",
    "hata",
]


class QueryStep(BaseModel):
    amac: str
    sql: str
    kolonlar: list[str] = Field(default_factory=list)
    satirlar: list[list[Any]] = Field(default_factory=list)
    satir_sayisi: int = 0
    hata: str | None = None
    sure_ms: float | None = None


class SonucTablosu(BaseModel):
    baslik: str
    kolonlar: list[str]
    satirlar: list[list[Any]]


class AgentResult(BaseModel):
    soru: str
    cevap: str
    durum: Durum
    adimlar: list[QueryStep] = Field(default_factory=list)
    varsayimlar: list[str] = Field(default_factory=list)
    tablo: SonucTablosu | None = None
    model: str = ""
    sure_sn: float = 0.0
    token_kullanimi: dict[str, int] = Field(default_factory=dict)
    teknik_ayrinti: str | None = None
