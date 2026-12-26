from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import ensure_utc, utcnow
from app.models.entities import Order
from app.services.commerce_service import ALLOWED_NEXT_STATUS, advance_order_status

logger = logging.getLogger(__name__)


def tick_order_lifecycle(interval_seconds: float | None = None) -> int:
    """
    Advance all active orders whose last update is older than `interval_seconds`.
    Safe against duplicate processing via expected_current + row locking.
    """
    interval = interval_seconds if interval_seconds is not None else get_settings().simulator_interval_seconds
    cutoff = utcnow() - timedelta(seconds=interval)
    active_statuses = [k for k, v in ALLOWED_NEXT_STATUS.items() if v is not None]

    transitioned = 0
    with SessionLocal() as db:
        candidates = db.execute(
            select(Order.id, Order.status, Order.updated_at).where(Order.status.in_(active_statuses))
        ).all()

    for order_id, status, updated_at in candidates:
        if ensure_utc(updated_at) <= cutoff:
            with SessionLocal() as db:
                new_status = advance_order_status(db, order_id, expected_current=status)
                if new_status:
                    transitioned += 1
                    logger.info("Order %s transitioned %s -> %s", order_id, status, new_status)
    return transitioned


class OrderLifecycleSimulator:
    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = max(1.0, float(interval_seconds))
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def _run(self) -> None:
        poll_sleep = min(5.0, max(1.0, self.interval_seconds / 2.0))
        while not self._stop_event.is_set():
            try:
                await asyncio.to_thread(tick_order_lifecycle, self.interval_seconds)
            except Exception as exc:
                logger.exception("Order simulator tick failed: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=poll_sleep)
            except asyncio.TimeoutError:
                pass

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run(), name="twiggy-order-simulator")
            logger.info("Order lifecycle simulator started (interval=%.1fs)", self.interval_seconds)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
            logger.info("Order lifecycle simulator stopped")
