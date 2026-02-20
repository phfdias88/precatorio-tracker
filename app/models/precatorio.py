from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    String,
    Numeric,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class StatusPrecatorio(str, PyEnum):
    PENDENTE = "PENDENTE"
    EM_ANALISE = "EM_ANALISE"
    APROVADO = "APROVADO"
    PAGO = "PAGO"
    CANCELADO = "CANCELADO"


class Precatorio(Base):
    __tablename__ = "precatorios"
    __table_args__ = (
        Index("ix_precatorios_numero_processo", "numero_processo"),
        Index("ix_precatorios_cpf_cnpj", "cpf_cnpj"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero_processo: Mapped[str] = mapped_column(String(50), unique=True)
    cpf_cnpj: Mapped[str] = mapped_column(String(18))
    beneficiario: Mapped[str] = mapped_column(String(255))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    tribunal: Mapped[str] = mapped_column(String(100))
    vara: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default=StatusPrecatorio.PENDENTE.value
    )
    data_publicacao: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
