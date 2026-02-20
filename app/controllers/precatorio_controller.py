from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.precatorio import (
    CrawlerRequest,
    PrecatorioCreate,
    PrecatorioListOut,
    PrecatorioOut,
    PrecatorioUpdate,
)
from app.services.crawler_service import CrawlerService
from app.services.precatorio_service import PrecatorioService
from app.utils.tribunal_urls import gerar_url_consulta

router = APIRouter(prefix="/precatorios", tags=["Precatórios"])

crawler = CrawlerService()


@router.get("/tribunais")
async def listar_tribunais():
    """Retorna a lista de tribunais suportados pelo crawler (DataJud/CNJ)."""
    return {"tribunais": crawler.tribunais_disponiveis}


@router.post("/buscar")
async def buscar_precatorios(
    req: CrawlerRequest,
    _user: User = Depends(get_current_user),
):
    """
    Busca processos judiciais reais via API DataJud/CNJ.

    O termo pode ser:
    - Número de processo (ex: 0000832-35.2018.4.01.3202)
    - CPF/CNPJ (apenas dígitos)
    - Termo genérico de busca
    """
    try:
        resultados = await crawler.buscar(req.termo, req.tribunal)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "termo": req.termo,
        "tribunal": req.tribunal,
        "quantidade": len(resultados),
        "resultados": [
            {
                "numero_processo": r.numero_processo,
                "cpf_cnpj": r.cpf_cnpj,
                "beneficiario": r.beneficiario,
                "valor": float(r.valor),
                "tribunal": r.tribunal,
                "vara": r.vara,
                "data_publicacao": (
                    r.data_publicacao.isoformat() if r.data_publicacao else None
                ),
                "classe": r.classe,
                "assuntos": r.assuntos,
                "grau": r.grau,
                "link_tribunal": gerar_url_consulta(r.numero_processo, r.tribunal),
            }
            for r in resultados
        ],
    }


@router.post("/", response_model=PrecatorioOut, status_code=201)
async def criar_precatorio(
    data: PrecatorioCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = PrecatorioService(db)
    return await service.create(data, user.id)


@router.get("/", response_model=PrecatorioListOut)
async def listar_precatorios(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = PrecatorioService(db)
    return await service.list(user.id, skip, limit)


@router.get("/{precatorio_id}", response_model=PrecatorioOut)
async def obter_precatorio(
    precatorio_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = PrecatorioService(db)
    return await service.get(precatorio_id, user.id)


@router.patch("/{precatorio_id}", response_model=PrecatorioOut)
async def atualizar_precatorio(
    precatorio_id: int,
    data: PrecatorioUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = PrecatorioService(db)
    return await service.update(precatorio_id, data, user.id)


@router.delete("/{precatorio_id}", status_code=204)
async def excluir_precatorio(
    precatorio_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    service = PrecatorioService(db)
    await service.delete(precatorio_id, user.id)
