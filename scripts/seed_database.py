"""Idempotent database seeding script for Twiggy + Genie."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import Base, SessionLocal, engine
from app.models import entities  # noqa: F401
from app.services.seed_service import seed_dataset


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        stats = seed_dataset(db, dataset_dir=ROOT / "data")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
