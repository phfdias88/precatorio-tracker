from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.precatorio import Precatorio
from app.repositories.precatorio_repository import PrecatorioRepository
from app.schemas.precatorio import PrecatorioCreate, PrecatorioUpdate


class PrecatorioService:
    def __init__(self, db: AsyncSession):
        self.repo = PrecatorioRepository(db)

    async def create(self, data: PrecatorioCreate, user_id: int) -> Precatorio:
        existing = await self.repo.get_by_numero_processo(data.numero_processo)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Precatório com este número de processo já existe",
            )

        precatorio = Precatorio(user_id=user_id, **data.model_dump())
        return await self.repo.create(precatorio)

    async def get(self, precatorio_id: int, user_id: int) -> Precatorio:
        precatorio = await self.repo.get_by_id(precatorio_id, user_id)
        if not precatorio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Precatório não encontrado")
        return precatorio

    async def list(self, user_id: int, skip: int = 0, limit: int = 50) -> dict:
        items = await self.repo.list_by_user(user_id, skip, limit)
        total = await self.repo.count_by_user(user_id)
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    async def update(self, precatorio_id: int, data: PrecatorioUpdate, user_id: int) -> Precatorio:
        precatorio = await self.get(precatorio_id, user_id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(precatorio, field, value)
        return await self.repo.update(precatorio)

    async def delete(self, precatorio_id: int, user_id: int) -> None:
        precatorio = await self.get(precatorio_id, user_id)
        await self.repo.delete(precatorio)
