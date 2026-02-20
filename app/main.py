from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.controllers import auth_controller, diario_controller, precatorio_controller
from app.core.database import engine, Base
from app.config.settings import settings
from app.models.diario_download import DiarioDownload  # noqa: F401 — registra tabela


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Precatorio Manager API",
    description="Sistema de monitoramento e gestao de precatorios",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — em produção o frontend é servido pelo mesmo servidor
origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

if settings.APP_ENV == "production":
    origins.append(f"http://{settings.DOMAIN}")
    origins.append(f"https://{settings.DOMAIN}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_controller.router, prefix="/api/v1")
app.include_router(precatorio_controller.router, prefix="/api/v1")
app.include_router(diario_controller.router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "ok"}


# ── Servir frontend estático em produção ──
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

if STATIC_DIR.exists():
    # Servir assets (js, css, imagens)
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    # Catch-all: qualquer rota que não seja /api ou /health retorna index.html (SPA)
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Se o arquivo existe em static/, servir ele
        file_path = STATIC_DIR / full_path
        if full_path and file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        # Senão, retorna index.html para o React Router
        return FileResponse(STATIC_DIR / "index.html")
