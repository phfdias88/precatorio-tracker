from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class PrecatorioCreate(BaseModel):
    numero_processo: str = Field(min_length=5, max_length=50)
    cpf_cnpj: str = Field(min_length=11, max_length=18)
    beneficiario: str = Field(min_length=2, max_length=255)
    valor: Decimal = Field(gt=0)
    tribunal: str = Field(min_length=2, max_length=100)
    vara: str | None = Field(default=None, max_length=150)
    data_publicacao: datetime | None = None
    observacoes: str | None = None

    @field_validator("cpf_cnpj")
    @classmethod
    def validate_cpf_cnpj(cls, v: str) -> str:
        cleaned = "".join(c for c in v if c.isdigit())
        if len(cleaned) not in (11, 14):
            raise ValueError("CPF deve ter 11 dígitos e CNPJ deve ter 14 dígitos")
        return v


class PrecatorioUpdate(BaseModel):
    beneficiario: str | None = Field(default=None, max_length=255)
    valor: Decimal | None = Field(default=None, gt=0)
    status: str | None = None
    vara: str | None = Field(default=None, max_length=150)
    observacoes: str | None = None


class PrecatorioOut(BaseModel):
    id: int
    numero_processo: str
    cpf_cnpj: str
    beneficiario: str
    valor: Decimal
    tribunal: str
    vara: str | None
    status: str
    data_publicacao: datetime | None
    observacoes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PrecatorioListOut(BaseModel):
    items: list[PrecatorioOut]
    total: int
    skip: int
    limit: int


class CrawlerRequest(BaseModel):
    """Payload para solicitar busca no crawler via DataJud/CNJ."""
    termo: str = Field(
        min_length=5,
        max_length=100,
        description="Número do processo (ex: 0000832-35.2018.4.01.3202) ou termo de busca",
    )
    tribunal: str = Field(default="TRF1", max_length=20)
