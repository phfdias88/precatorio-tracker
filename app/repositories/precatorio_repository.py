from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.precatorio import Precatorio


class PrecatorioRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, precatorio_id: int, user_id: int) -> Precatorio | None:
        result = await self.db.execute(
            select(Precatorio).where(
                Precatorio.id == precatorio_id,
                Precatorio.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_numero_processo(self, numero: str) -> Precatorio | None:
        result = await self.db.execute(
            select(Precatorio).where(Precatorio.numero_processo == numero)
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self, user_id: int, skip: int = 0, limit: int = 50
    ) -> list[Precatorio]:
        result = await self.db.execute(
            select(Precatorio)
            .where(Precatorio.user_id == user_id)
            .order_by(Precatorio.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_user(self, user_id: int) -> int:
        result = await self.db.execute(
            select(func.count()).select_from(Precatorio).where(Precatorio.user_id == user_id)
        )
        return result.scalar_one()

    async def create(self, precatorio: Precatorio) -> Precatorio:
        self.db.add(precatorio)
        await self.db.commit()
        await self.db.refresh(precatorio)
        return precatorio

    async def update(self, precatorio: Precatorio) -> Precatorio:
        await self.db.commit()
        await self.db.refresh(precatorio)
        return precatorio

    async def delete(self, precatorio: Precatorio) -> None:
        await self.db.delete(precatorio)
        await self.db.commit()
