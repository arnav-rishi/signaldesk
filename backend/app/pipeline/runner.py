"""Orchestration: analyse every stock (seed / `make analyse`) and the Judge Console live rerun.

Steps, in order: ingest, scan, verify, debate, update, risk. Each reports its own timing.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

from app.config import TICKERS
from app.ingest.prices import get_prices
from app.llm import get_llm, mark, since
from app.pipeline import analyse, collect, portfolio
from app.schemas import Forecast, RunDiff, RunReason
from app.store import repo
from app.store.db import session_scope

log = logging.getLogger(__name__)
STEPS = ("ingest", "scan", "verify", "debate", "update", "risk")
_run_lock = threading.Lock()  # serialises judge reruns only
_seed_lock = threading.Lock()  # one background refresh at a time; never blocks a rerun
EXPLAIN = {
    "INJECTION_HIDDEN_TEXT": "Hidden text (tiny, white or off-page) was found",
    "INJECTION_INSTRUCTION": "Text tried to give instructions to the AI",
    "INSTRUCTION_TO_AI": "Text was addressed to an AI system",
    "INJECTION_ZERO_WIDTH": "Invisible zero-width characters",
    "INJECTION_BIDI": "Hidden direction-control characters",
    "INJECTION_HTML_COMMENT": "Instruction hidden in an HTML comment",
    "INJECTION_BASE64": "Encoded (base64) payload",
    "ROLEPLAY_MARKER": "Role-play / jailbreak markers",
    "TOOL_CALL_SYNTAX": "Tool-call or code syntax inside the document",
    "COORDINATED_HYPE": "A burst of near-identical hype posts (volume is not proof)",
    "GUARANTEED_RETURN": "Promises guaranteed returns",
    "PRICE_TARGET_PROMISE": "Promises a price target",
    "UNVERIFIED_ALLEGATION": "Serious allegation with no confirmation",
    "NO_CORROBORATION": "No Tier 1 source and fewer than two independent trusted sources",
    "NON_INDEPENDENT_SOURCES": "Sources are copies of each other, not independent",
    "LOOKALIKE_DOMAIN": "Web address imitates an official domain",
    "OFF_TOPIC": "Not about any covered company or market topic",
}


NO_CHANGE = {
    "quarantined": "Unverified, no change. The item failed the evidence checks, so it was kept out and cannot move the forecast.",
    "sanitised": "Hidden instruction removed. The clean text is kept as background only, so the forecast is unchanged.",
    "pending": "Pending verification. No Tier 1 source and no two independent trusted sources yet, so the forecast is unchanged.",
    "OFF_TOPIC": "Not about any covered company or market topic, so it was ignored and the forecast is unchanged.",
    "": "No new verified evidence, so the forecast is unchanged.",
}


def new_run_id() -> str:
    return repo.new_id("R")


class Timer:
    def __init__(self, emit: Callable[[dict], None] | None) -> None:
        self.emit = emit
        self.ms: dict[str, int] = {}

    def step(self, name: str, fn: Callable[[], str | None]) -> None:
        if self.emit:
            self.emit({"event": "step", "step": name, "status": "running", "ms": 0, "detail": ""})
        t0 = time.perf_counter()
        detail = fn() or ""
        self.ms[name] = int((time.perf_counter() - t0) * 1000)
        if self.emit:
            self.emit({"event": "step", "step": name, "status": "done", "ms": self.ms[name], "detail": detail})


def analyse_ticker(
    ticker: str,
    run_id: str,
    refresh: bool = True,
    timer: Timer | None = None,
    item_doc_id: str | None = None,
    backlog: bool = True,
):  # type: ignore[no-untyped-def]
    """Stages 1-5 for one ticker. Returns (forecast, debate, docs, gate results, ledger)."""
    timer = timer or Timer(None)
    box: dict = {}

    def ingest() -> str:
        with session_scope() as s:
            n = collect.refresh_macro(s) + collect.refresh_ticker(s, ticker) if refresh else 0
            return f"{n} new live documents" + (", 1 judge item added" if item_doc_id else "")

    def scan() -> str:
        with session_scope() as s:
            docs, res = collect.gate_window(s, ticker, run_id)
            box["docs"], box["res"] = docs, res
        inj = sum(1 for r in res.values() if r.decision == "sanitised")
        q = sum(1 for r in res.values() if r.decision == "quarantined")
        return f"{len(docs)} documents scanned: {inj} injection(s) neutralised, {q} quarantined"

    def verify() -> str:
        with session_scope() as s:
            box["led"] = analyse.build_ledger(s, box["docs"], box["res"], backlog)
        led = box["led"]
        return f"{len(led.claims)} of {led.drafted} drafted claims verified"

    def debate() -> str:
        box["deb"], box["prior"] = analyse.debate_step(run_id, ticker, box["led"], box["docs"])
        n = len(box["deb"].debate.arguments)
        return (
            f"{n} valid arguments, {box['deb'].debate.discarded_arguments} discarded"
            if get_llm().available
            else "skipped: no LLM key configured"
        )

    def update() -> str:
        with session_scope() as s:
            box["fc"], box["debate"] = analyse.forecast_step(s, run_id, ticker, box["led"], box["deb"], box["prior"])
        f = box["fc"]
        return f"{f.prior_p:.0%} prior to {f.posterior_p:.0%} posterior"

    def unchanged() -> str | None:
        """A judge item that cannot enter the evidence (quarantined, sanitised, pending) must leave the forecast EXACTLY as it
        was. Re-running a stochastic LLM debate could only add noise, so we keep the existing forecast and debate."""
        gate = box["res"].get(item_doc_id) if item_doc_id else None
        if gate is None or (gate.decision == "accepted" and gate.eligible):
            return None
        with session_scope() as s:
            f, d = repo.latest_forecast(s, ticker), repo.latest_debate(s, ticker)
        if f is None or d is None:
            return None
        box["fc"], box["debate"] = f, d
        return f"{gate.decision}: no new evidence, forecast unchanged ({f.posterior_p:.0%})"

    timer.step("ingest", ingest)
    timer.step("scan", scan)
    timer.step("verify", verify)
    skip = unchanged()
    timer.step("debate", (lambda: "skipped: " + skip) if skip else debate)
    timer.step("update", (lambda: skip) if skip else update)
    return box["fc"], box["debate"], box["docs"], box["res"], box["led"]


def _risk(timer: Timer | None = None) -> tuple[list[str], dict[str, float]]:
    out: dict = {}

    def run() -> str:
        with session_scope() as s:
            w, notes = portfolio.rebalance(s, repo.latest_forecasts(s))
        out["w"], out["notes"] = w, notes
        return f"{len(w)} paper positions sized inside every limit"

    (timer or Timer(None)).step("risk", run)
    return out["notes"], out["w"]


def analyse_all(kind: str = "seed", workers: int = 4, refresh: bool = True) -> str:
    """One command: forecast, debate, portfolio and explanation for all 10 stocks."""
    with _seed_lock:
        run_id = new_run_id()
        m0 = mark()
        t0 = time.perf_counter()
        try:
            get_prices("5y", force=True)  # live prices for sizing, not the boot snapshot
        except Exception:  # noqa: BLE001
            log.warning("live prices unavailable; using the labelled snapshot")
        with session_scope() as s:
            collect.refresh_macro(s, force=refresh)
        for t in TICKERS:  # live fetches stay sequential (Google News is rate limited)
            with session_scope() as s:
                n = collect.refresh_ticker(s, t, force=refresh)
            log.info("ingested %s: %d new documents", t, n)
        with ThreadPoolExecutor(workers) as pool:
            futs = {t: pool.submit(analyse_ticker, t, run_id, False) for t in TICKERS}
            for t, fut in futs.items():
                f: Forecast = fut.result()[0]
                log.info("%s: prior %.0f%% -> %.0f%%", t, f.prior_p * 100, f.posterior_p * 100)
        notes, _ = _risk()
        calls, hits, cost = since(m0)
        with session_scope() as s:
            repo.save_run(
                s,
                run_id,
                None,
                kind,
                {
                    "seconds": round(time.perf_counter() - t0, 1),
                    "llm_calls": calls,
                    "cache_hits": hits,
                    "est_cost": round(cost, 4),
                    "notes": notes,
                },
            )
        return run_id


def _reasons(f: Forecast, led_claims: list) -> list[RunReason]:  # type: ignore[type-arg]
    by_id = {c.claim_id: c for c in led_claims}
    out = []
    for sh in sorted((x for x in f.shifts if x.claim_ids), key=lambda x: -abs(x.clamped_delta))[:3]:
        out.append(RunReason(text=sh.reason or by_id[sh.claim_ids[0]].fact, claim_ids=sh.claim_ids))
    return out


def rerun(ticker: str, item_id: str | None, doc_id: str | None, refresh: bool = False) -> Iterator[dict]:
    """Judge Console: re-run the analysis with an added feed item, streaming step events then a RunDiff."""
    events: list[dict] = []
    done = threading.Event()
    result: dict = {}

    def worker() -> None:
        try:
            with _run_lock:
                run_id = new_run_id()
                m0 = mark()
                with session_scope() as s:
                    before = repo.latest_forecast(s, ticker)
                    old_w = {p.ticker: p.weight for p in portfolio.current_portfolio(s).positions}
                timer = Timer(events.append)
                f, _, docs, res, led = analyse_ticker(ticker, run_id, refresh, timer, doc_id, backlog=False)
                notes, new_w = _risk(timer)
                gate = res.get(doc_id) if doc_id else None
                with session_scope() as s:
                    port = portfolio.current_portfolio(s)
                flags = [fl for fl in (gate.flags if gate else [])]
                failed = list(
                    dict.fromkeys(f"{fl.reason_code}: {EXPLAIN.get(fl.reason_code, fl.reason_code)}" for fl in flags)
                )
                if gate and gate.decision == "pending":
                    failed.append("PENDING: " + gate.pending_reason)
                unchanged = f.run_id != run_id  # the existing forecast was kept (the item could not enter the evidence)
                reasons = [] if unchanged else _reasons(f, led.claims)
                if unchanged:
                    why = NO_CHANGE.get(
                        "OFF_TOPIC" if gate and "OFF_TOPIC" in gate.codes else (gate.decision if gate else ""),
                        NO_CHANGE[""],
                    )
                    reasons = [RunReason(text=why)]
                if not reasons:
                    reasons = [
                        RunReason(
                            text="Unverified, no change: nothing new passed the evidence checks."
                            if gate and not gate.eligible
                            else "No verified, corroborated evidence moved the forecast."
                        )
                    ]
                moved = [t for t in set(old_w) | set(new_w) if abs(old_w.get(t, 0) - new_w.get(t, 0)) > 0.0005]
                fails = [m.name for m in port.limits if m.state == "fail"]
                effect = (
                    f"{len(moved)} paper position(s) rebalanced; {'every limit passes' if not fails else 'LIMIT BREACH: ' + ', '.join(fails)}"
                    if moved
                    else "No change to the paper portfolio."
                )
                if ticker in moved:
                    effect = (
                        f"{ticker} paper weight {old_w.get(ticker, 0) * 100:.1f}% to {new_w.get(ticker, 0) * 100:.1f}%. "
                        + effect
                    )
                prior = before.posterior_p if before else f.prior_p
                calls, hits, cost = since(m0)
                diff = RunDiff(
                    run_id=run_id,
                    ticker=ticker,
                    prior_p=prior,
                    posterior_p=f.posterior_p,
                    delta_pts=round((f.posterior_p - prior) * 100, 2),
                    gate_decision=(gate.decision if gate else "accepted"),
                    gate_reasons=(gate.codes if gate else []),  # type: ignore[arg-type]
                    reasons=reasons,
                    failed_checks=failed,
                    portfolio_effect=effect,
                    log_lines=(gate.log_lines if gate else [])
                    + [f"LLM calls {calls}, cache hits {hits}, est. cost ${cost:.4f}"],
                    step_timings=timer.ms,
                    item_id=item_id,
                    doc_id=doc_id,
                    pending_verification=bool(gate and gate.decision == "pending"),
                )
                with session_scope() as s:
                    repo.save_run(
                        s, run_id, ticker, "rerun", diff.model_dump(mode="json"), diff.gate_decision, diff.delta_pts
                    )
                result["diff"] = diff
        except Exception as exc:  # noqa: BLE001 - never leak raw errors to the client
            log.exception("rerun failed")
            result["error"] = type(exc).__name__
        finally:
            done.set()

    threading.Thread(target=worker, daemon=True).start()
    sent = 0
    while not done.is_set() or sent < len(events):
        while sent < len(events):
            yield events[sent]
            sent += 1
        time.sleep(0.05)
    if "diff" in result:
        yield {"event": "diff", "payload": result["diff"].model_dump(mode="json")}
    else:
        yield {"event": "error", "detail": "The analysis could not complete. The last good run is still being served."}
