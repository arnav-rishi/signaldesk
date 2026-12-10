"""Shared API helpers: RunMeta + disclaimer envelope, cached-mode handling."""

from __future__ import annotations

from datetime import datetime
from typing import TypeVar

from app.config import DISCLAIMER_EN, DISCLAIMER_HI
from app.ingest.normalise import utcnow
from app.llm import current_stats, get_llm
from app.schemas import Envelope, RunMeta
from app.store import repo
from app.store.db import session_scope

T = TypeVar("T")
STARTED = utcnow()


def make_meta(
    run_id: str | None = None, is_fallback: bool = False, cached_mode: bool = False, data_as_of: datetime | None = None
) -> RunMeta:
    st = current_stats()
    with session_scope() as s:
        rid = run_id or repo.latest_run_id(s)
        row = repo.get_run(s, rid) if rid else None
    payload = row.payload if row else {}
    return RunMeta(
        run_id=rid,
        started_at=row.started_at if row else STARTED,
        data_as_of=data_as_of or (row.started_at if row else None),
        is_fallback=is_fallback,
        cached_mode=cached_mode or bool(row and row.kind == "snapshot"),
        llm_calls=int(payload.get("llm_calls", st.calls)),
        cache_hits=int(payload.get("cache_hits", st.cache_hits)),
        est_cost=float(payload.get("est_cost", round(st.cost, 4))),
        llm_available=get_llm().available,
    )


def wrap(
    data: T,
    run_id: str | None = None,
    is_fallback: bool = False,
    cached_mode: bool = False,
    data_as_of: datetime | None = None,
) -> Envelope[T]:
    return Envelope[T](
        data=data,
        meta=make_meta(run_id, is_fallback, cached_mode, data_as_of),  # type: ignore[valid-type]
        disclaimer=DISCLAIMER_EN,
        disclaimer_hi=DISCLAIMER_HI,
    )
