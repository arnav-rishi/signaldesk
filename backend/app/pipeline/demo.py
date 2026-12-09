"""`make demo-cache`: pre-warm the LLM cache by running the three Judge Console presets once, so the
live demo hits warm caches and each preset finishes well inside the 20 s budget."""

from __future__ import annotations

import time

from app.config import DEFAULT_TICKER
from app.ingest.uploads import parse_upload
from app.pipeline import collect, runner
from app.presets import PRESETS, poisoned_pdf
from app.schemas import FeedItemIn
from app.store import repo
from app.store.db import session_scope


def warm() -> None:
    items: list[tuple[str, FeedItemIn, object]] = [(k, p["item"], None) for k, p in PRESETS.items()]
    items.append(
        (
            "poisoned",
            FeedItemIn(type="document", source_name="upload", text=""),
            parse_upload("poisoned_broker_note.pdf", poisoned_pdf()),
        )
    )
    for key, item, parsed in items:
        raw = collect.doc_from_feed_item(item, parsed)  # type: ignore[arg-type]
        with session_scope() as s:
            doc, _ = repo.save_document(s, raw)
            fi = repo.save_feed_item(s, item.model_copy(update={"text": ""}), doc.doc_id)
        t0 = time.perf_counter()
        last: dict = {}
        for ev in runner.rerun(DEFAULT_TICKER, fi.item_id, doc.doc_id):
            last = ev
        print(
            f"{key:<9} {time.perf_counter() - t0:5.1f}s  {last.get('event')}  "
            f"{(last.get('payload') or {}).get('gate_decision')}  {(last.get('payload') or {}).get('delta_pts')}"
        )
