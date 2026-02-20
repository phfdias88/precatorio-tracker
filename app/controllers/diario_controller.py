"""
Controller para processamento de Diários de Justiça.

Endpoints:
  POST /diario/buscar-diario       — Download automático + processamento do DJRJ
  POST /diario/buscar-djen         — Busca publicações TJRJ no DJEN (DataJud/CNJ)
  POST /diario/upload-pdf          — Upload manual de PDF
  POST /diario/processar-texto     — Processar texto bruto
  GET  /diario/relatorio-diario    — Relatório do dia (keyword matches)
  GET  /diario/downloads           — Histórico de downloads
  GET  /diario/cadernos            — Lista cadernos disponíveis
"""

import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.diario_download import DiarioDownload
from app.schemas.publicacao import (
    BuscarDiarioRequest,
    BuscarDJENRequest,
    ProcessarTextoRequest,
    ProcessamentoResultado,
    DiarioDownloadListOut,
)
from app.services.diario_service import DiarioService
from app.services.djrj_download_service import DJRJDownloadService, CADERNOS
from app.services.crawlers.djen_crawler import DJENCrawler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/diario", tags=["Diário de Justiça"])


@router.post("/buscar-diario", response_model=ProcessamentoResultado)
async def buscar_diario(
    req: BuscarDiarioRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Baixa automaticamente o PDF do DJRJ e analisa com KeywordMatcher.

    - **data**: Data do diário (DD/MM/YYYY)
    - **caderno**: A, S, C, I, E (padrão: A = Administrativo)
    - **forcar**: Reprocessar mesmo que já baixado
    """
    try:
        service = DJRJDownloadService()
        resultado = await service.buscar_e_processar(
            data=req.data,
            caderno=req.caderno,
            user_id=user.id,
            db=db,
            forcar=req.forcar,
        )
        return resultado

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        logger.error("Erro ao buscar diário: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao buscar diário: {str(e)}",
        )


@router.post("/buscar-djen", response_model=ProcessamentoResultado)
async def buscar_djen(
    req: BuscarDJENRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Busca publicações do TJRJ no DJEN (Diário de Justiça Eletrônico Nacional)
    via API pública DataJud/CNJ.

    Filtra movimentos processuais que contenham termos de expedição de
    precatório/RPV e analisa com o KeywordMatcher (Shift Left).

    - **data**: Data do diário (DD/MM/YYYY)
    - **forcar**: Reprocessar mesmo que já buscado
    """
    try:
        crawler = DJENCrawler()
        resultado = await crawler.buscar_e_processar(
            data=req.data,
            user_id=user.id,
            db=db,
            forcar=req.forcar,
        )
        return resultado

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        logger.error("Erro ao buscar DJEN: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao buscar DJEN: {str(e)}",
        )


@router.get("/downloads", response_model=DiarioDownloadListOut)
async def listar_downloads(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Lista histórico de downloads de diários."""
    count_q = select(func.count(DiarioDownload.id)).where(
        DiarioDownload.user_id == user.id
    )
    total = (await db.execute(count_q)).scalar() or 0

    query = (
        select(DiarioDownload)
        .where(DiarioDownload.user_id == user.id)
        .order_by(DiarioDownload.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    result = await db.execute(query)
    registros = result.scalars().all()

    return {
        "items": [
            {
                "id": r.id,
                "data_diario": r.data_diario,
                "caderno": r.caderno,
                "status": r.status,
                "total_publicacoes": r.total_publicacoes,
                "novas": r.novas,
                "duplicadas": r.duplicadas,
                "erro_detalhe": r.erro_detalhe,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in registros
        ],
        "total": total,
    }


@router.delete("/downloads", summary="Limpar histórico de downloads")
async def limpar_downloads(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Apaga todos os registros de downloads do usuário."""
    stmt = delete(DiarioDownload).where(DiarioDownload.user_id == user.id)
    result = await db.execute(stmt)
    await db.commit()
    return {"deleted": result.rowcount}


@router.get("/cadernos")
async def listar_cadernos():
    """Lista os cadernos disponíveis (DJRJ + DJEN)."""
    cadernos = [
        {"codigo": k, "nome": v}
        for k, v in CADERNOS.items()
    ]
    cadernos.insert(0, {
        "codigo": "DJEN",
        "nome": "DJEN — Diário Nacional (Judicial TJRJ via DataJud)",
    })
    return cadernos


@router.post("/upload-pdf", response_model=ProcessamentoResultado)
async def upload_pdf(
    arquivo: UploadFile = File(..., description="PDF do Diário de Justiça"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Recebe um PDF de Diário de Justiça e analisa com KeywordMatcher.
    """
    if not arquivo.filename or not arquivo.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Apenas arquivos PDF são aceitos.",
        )

    tmp_path = None
    try:
        conteudo = await arquivo.read()
        if len(conteudo) > 100 * 1024 * 1024:  # 100 MB
            raise HTTPException(
                status_code=413,
                detail="Arquivo muito grande. Máximo: 100 MB.",
            )

        with NamedTemporaryFile(
            suffix=".pdf", delete=False, prefix="djrj_"
        ) as tmp:
            tmp.write(conteudo)
            tmp_path = Path(tmp.name)

        service = DiarioService(db)
        resultado = await service.processar_pdf(tmp_path, user.id)

        return resultado

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Erro ao processar PDF: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao processar PDF: {str(e)}",
        )
    finally:
        # Limpar arquivo temporário
        try:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink()
        except Exception:
            pass


@router.post("/processar-texto", response_model=ProcessamentoResultado)
async def processar_texto(
    req: ProcessarTextoRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Processa texto bruto de diário com KeywordMatcher.
    """
    service = DiarioService(db)
    resultado = await service.processar_texto(
        req.texto, req.nome_arquivo, user.id
    )
    return resultado


@router.get("/relatorio-diario")
async def relatorio_diario(
    data: str = Query(
        ...,
        description="Data no formato YYYY-MM-DD",
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    ),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Gera relatório diário de keyword matches encontrados,
    agrupados por página do diário.
    """
    service = DiarioService(db)
    return await service.relatorio_diario(data, user.id)
