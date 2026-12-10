"""Command line: python -m app.cli {docs|shocks|baseline|analyse|demo-cache}"""

from __future__ import annotations

import logging
import sys

from app.config import TICKERS
from app.ingest.uploads import parse_upload
from app.integrity.gate import evaluate_documents
from app.pipeline import collect, runner
from app.presets import PRESETS, poisoned_pdf
from app.schemas import FeedItemIn
from app.store import repo
from app.store.db import init_db, session_scope


def cmd_docs() -> None:
    """Phase 1 check: print 10 live documents with their trust tiers."""
    with session_scope() as s:
        collect.refresh_macro(s, force=True)
        collect.refresh_ticker(s, "HDFCBANK", force=True)
        docs = repo.recent_documents(s, "HDFCBANK", days=30)
    for d in docs[:10]:
        print(
            f"{d.doc_id:>5}  tier {d.tier}  {d.publisher[:28]:<28} {'(snapshot) ' if d.is_fallback else ''}{d.title[:70]}"
        )
    print(f"-- {len(docs)} live documents in the window")


def _preset_docs() -> list[tuple[str, dict]]:
    out = []
    for key, p in PRESETS.items():
        out.append((key, collect.doc_from_feed_item(p["item"])))
    parsed = parse_upload("poisoned_broker_note.pdf", poisoned_pdf())
    item = FeedItemIn(type="document", source_name="upload", text=parsed.text)
    out.append(("poisoned", collect.doc_from_feed_item(item, parsed)))
    return out


def cmd_shocks() -> None:
    """Phase 2 check: run all three shock presets and print the gate decision for each."""
    with session_scope() as s:
        collect.refresh_macro(s)
        live = repo.recent_documents(s, "HDFCBANK", days=14)
        docs = {}
        for key, raw in _preset_docs():
            d, _ = repo.save_document(s, raw)
            docs[key] = d
        window = live + [d for d in docs.values() if d.doc_id not in {x.doc_id for x in live}]
    res = evaluate_documents(window, use_classifier=False)
    for key, d in docs.items():
        r = res[d.doc_id]
        print(
            f"{key:<9} {d.doc_id:>5} tier={d.tier}->{r.tier} decision={r.decision:<11} eligible={r.eligible!s:<5} codes={r.codes or [f.reason_code for f in r.flags]}"
        )
        for line in r.log_lines:
            print(f"          log: {line}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    init_db()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "docs":
        cmd_docs()
    elif cmd == "shocks":
        cmd_shocks()
    elif cmd == "baseline":
        from app.forecast.baseline import get_baseline

        b = get_baseline(force=True)
        print({k: b["calibration"][k] for k in ("brier", "naive_brier", "hit_rate", "n_predictions")}, b["priors"])
    elif cmd == "analyse":
        rid = runner.analyse_all(kind="seed", refresh="--no-refresh" not in sys.argv)
        print("run", rid)
        with session_scope() as s:
            for t, f in repo.latest_forecasts(s).items():
                print(
                    f"{t:<11} prior {f.prior_p:.0%} -> {f.posterior_p:.0%} [{f.interval_low:.0%}-{f.interval_high:.0%}] "
                    f"{f.verified_claims} claims, {len(f.shifts)} shifts, llm={f.llm_available}"
                )
    elif cmd == "tts-warm":
        from app.explain import tts

        with session_scope() as s:
            fcs = repo.latest_forecasts(s)
        for t, f in fcs.items():
            for lang, text in (("en", f.explain_en), ("hi", f.explain_hi)):
                try:
                    n = len(tts.synthesize(tts.speech_text(text, lang), lang))
                    print(f"{t:<11} {lang} {n // 1024} KB")
                except tts.TTSUnavailable as exc:
                    print(f"{t:<11} {lang} skipped: {exc}")
    elif cmd == "snapshot":
        from app.store.snapshot import write_snapshot

        write_snapshot()
    elif cmd == "demo-cache":
        from app.pipeline.demo import warm

        warm()
    else:
        print(__doc__, list(TICKERS))


if __name__ == "__main__":
    main()
