"""Schemas Pydantic para o módulo de Diário de Justiça."""

from pydantic import BaseModel, Field


class ProcessarTextoRequest(BaseModel):
    """Payload para processar texto bruto de diário."""
    texto: str = Field(
        min_length=50,
        description="Texto completo ou parcial de um Diário de Justiça",
    )
    nome_arquivo: str = Field(
        default="texto_manual",
        max_length=255,
        description="Nome de referência para rastreabilidade",
    )


class ProcessamentoResultado(BaseModel):
    """Resultado do processamento de um diário (keyword matches)."""
    arquivo: str | None = None
    status: str
    total_paginas: int = 0
    paginas_com_match: int = 0
    total_matches: int = 0
    paginas: list[dict] = []
    mensagem: str | None = None


class BuscarDiarioRequest(BaseModel):
    """Payload para buscar e processar PDF do DJRJ automaticamente."""
    data: str = Field(
        description="Data do diário no formato DD/MM/YYYY",
        pattern=r"^\d{2}/\d{2}/\d{4}$",
    )
    caderno: str = Field(
        default="A",
        description=(
            "Caderno DJRJ: A (Administrativo), S (Judicial 2ª Inst), "
            "C (Judicial 1ª Capital), I (Judicial 1ª Interior), E (Editais). "
            "Nota: S, C, I descontinuados após 12/11/2024 (migraram para DJEN)."
        ),
        pattern=r"^[ASCIEascie]$",
    )
    forcar: bool = Field(
        default=False,
        description="Reprocessar mesmo que já tenha sido baixado",
    )


class BuscarDJENRequest(BaseModel):
    """Payload para buscar publicações do DJEN (DataJud/CNJ)."""
    data: str = Field(
        description="Data do diário no formato DD/MM/YYYY",
        pattern=r"^\d{2}/\d{2}/\d{4}$",
    )
    forcar: bool = Field(
        default=False,
        description="Reprocessar mesmo que já tenha sido buscado",
    )


class DiarioDownloadOut(BaseModel):
    """Registro de download de diário."""
    id: int
    data_diario: str
    caderno: str
    status: str
    total_publicacoes: int
    novas: int
    duplicadas: int
    erro_detalhe: str | None
    created_at: str | None

    model_config = {"from_attributes": True}


class DiarioDownloadListOut(BaseModel):
    items: list[DiarioDownloadOut]
    total: int
