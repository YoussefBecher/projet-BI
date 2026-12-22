"""Point d'entrée : création de l'application FastAPI."""

import logging
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.routes import router as v1_router
from app.core.config import get_settings
from app.db.session import get_engine
from app.schemas.models import HealthOut

logger = logging.getLogger("ventes_api")
STATIC_DIR = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API REST en lecture seule sur l'entrepôt de données `dw_ventes` "
            "(modèle en étoile alimenté par Talend). Mêmes indicateurs et filtres "
            "que le tableau de bord Tableau."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET"],
        allow_headers=["X-API-Key", "Content-Type"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        # La page et ses fichiers (JS, CSS) sont revalidés à chaque chargement : après une
        # mise à jour, le navigateur ne garde jamais une ancienne version en cache.
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        logger.info(
            "%s %s -> %s (%.1f ms) rid=%s",
            request.method,
            request.url.path,
            response.status_code,
            ms,
            request_id,
        )
        return response

    @app.exception_handler(SQLAlchemyError)
    async def db_error_handler(request: Request, exc: SQLAlchemyError):
        rid = getattr(request.state, "request_id", None)
        logger.exception("Erreur base de données rid=%s", rid)
        return JSONResponse(
            status_code=503,
            content={"detail": "Base de données indisponible", "request_id": rid},
        )

    @app.get("/", include_in_schema=False)
    def accueil():
        """Tableau de bord web (consomme l'API /api/v1)."""
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health", response_model=HealthOut, tags=["Santé"], summary="Liveness")
    def health():
        return HealthOut(status="ok", version=settings.app_version)

    @app.get(
        "/health/ready",
        response_model=HealthOut,
        tags=["Santé"],
        summary="Readiness (teste la base)",
    )
    def ready():
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return HealthOut(status="ok", version=settings.app_version, database="up")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(v1_router)
    return app


app = create_app()
