"""
Modelo para rastrear downloads de Diários de Justiça.

Registra cada download realizado do TJRJ para auditoria e dedup.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DiarioDownload(Base):
    __tablename__ = "diario_downloads"
    __table_args__ = (
        Index("ix_diario_downloads_data_caderno", "data_diario", "caderno"),
        Index("ix_diario_downloads_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    data_diario: Mapped[str] = mapped_column(String(10))  # DD/MM/YYYY
    caderno: Mapped[str] = mapped_column(String(10))  # A, S, C, I, E, DJEN

    status: Mapped[str] = mapped_column(
        String(20), default="processando"
    )  # processando, sucesso, erro

    total_publicacoes: Mapped[int] = mapped_column(Integer, default=0)
    novas: Mapped[int] = mapped_column(Integer, default=0)
    duplicadas: Mapped[int] = mapped_column(Integer, default=0)

    erro_detalhe: Mapped[str | None] = mapped_column(Text, nullable=True)

    # JSON serializado com matches do KeywordMatcher por página
    keyword_report: Mapped[str | None] = mapped_column(Text, nullable=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
