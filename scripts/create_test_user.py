"""Create a test user and print a bearer token for local REST/MCP testing."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import Base, SessionLocal, engine
from app.models import entities  # noqa: F401
from app.services.auth_service import create_eval_user_token


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an isolated Twiggy test user & token")
    parser.add_argument("--diet", default="veg", choices=["veg", "jain", "eggetarian", "nonveg"])
    parser.add_argument("--allergens", default="peanuts", help="Comma-separated allergens")
    parser.add_argument("--city", default="Bengaluru")
    parser.add_argument("--budget", type=float, default=500.0)
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    allergens = [a.strip() for a in args.allergens.split(",") if a.strip()]
    with SessionLocal() as db:
        user, token = create_eval_user_token(
            db, diet=args.diet, allergens=allergens, city=args.city, budget=args.budget
        )
    print(json.dumps({"user_id": user.id, "email": user.email, "token": token}, indent=2))


if __name__ == "__main__":
    main()
