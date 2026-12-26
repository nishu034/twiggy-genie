from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from starlette.routing import Route

from app.api import auth, chat, commerce, health
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.exceptions import TwiggyError
from app.mcp.server import mcp_asgi_app, mcp_server
from app.models import entities  # noqa: F401 - register ORM models
from app.services.seed_service import seed_dataset
from app.simulator.lifecycle import OrderLifecycleSimulator

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _bootstrap_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        count = db.execute(select(func.count(entities.Restaurant.id))).scalar() or 0
        if count < 120:
            try:
                stats = seed_dataset(db)
                logger.info("Seeded dataset: %s", stats)
            except FileNotFoundError as exc:
                logger.warning("Dataset auto-seed skipped: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _bootstrap_database()
    simulator = OrderLifecycleSimulator(settings.simulator_interval_seconds)
    async with mcp_server.session_manager.run():
        if settings.simulator_enabled:
            simulator.start()
        try:
            yield
        finally:
            await simulator.stop()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Twiggy + Genie API",
        version="1.0.0",
        description=(
            "Production-ready AI food ordering platform with Commerce REST API, "
            "authenticated remote MCP server (POST /mcp), Genie AI agent, and code-level safety guardrails."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=r"https://.*\.vercel\.app" if settings.app_env == "production" else None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    @app.exception_handler(TwiggyError)
    async def twiggy_error_handler(_request: Request, exc: TwiggyError):
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.get("/")
    def root():
        return {
            "service": "Twiggy + Genie",
            "docs": "/docs",
            "health": "/health",
            "mcp": "/mcp",
            "eval_token": "/api/eval/token",
        }

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(commerce.router)
    app.include_router(chat.router)

    # Mount MCP directly at BOTH /mcp and /mcp/ so clients never receive a 307 redirect
    app.routes.append(
        Route("/mcp", endpoint=mcp_asgi_app, methods=["GET", "POST", "DELETE", "OPTIONS"])
    )
    app.routes.append(
        Route("/mcp/", endpoint=mcp_asgi_app, methods=["GET", "POST", "DELETE", "OPTIONS"])
    )

    return app


app = create_app()
