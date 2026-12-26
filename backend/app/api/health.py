from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Dish, Restaurant

router = APIRouter(tags=["Health"])


@router.get("/health")
@router.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    rest_count = db.execute(select(func.count(Restaurant.id))).scalar() or 0
    dish_count = db.execute(select(func.count(Dish.id))).scalar() or 0
    ai_mode = (
        "gemini"
        if (settings.ai_provider == "gemini" or (settings.ai_provider == "auto" and bool(settings.gemini_api_key)))
        else "local_deterministic_mcp"
    )
    return {
        "status": "ok",
        "service": "twiggy-genie",
        "restaurants": int(rest_count),
        "dishes": int(dish_count),
        "ai_mode": ai_mode,
        "mcp_endpoint": "/mcp",
        "simulator_enabled": settings.simulator_enabled,
    }
