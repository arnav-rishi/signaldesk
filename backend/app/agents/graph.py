"""LangGraph debate: Bull, Bear, Risk skeptic and Macro argue in two rounds (opening, rebuttal), then the
Judge forms a thesis. Agents see the evidence ledger and may cite only claim_ids from it: any argument
with an unknown or missing citation is discarded by code before the judge sees it."""

from __future__ import annotations

import logging
import operator
import statistics
from dataclasses import dataclass, field
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.agents import prompts
from app.forecast.engine import ProposedShift
from app.llm import LLMUnavailable, get_llm
from app.schemas import AgentArgument, Claim, Debate, JudgeVerdict, Verdict

log = logging.getLogger(__name__)
AGENTS = ("bull", "bear", "risk", "macro")
STANCE_SCORE = {"positive": 1.0, "negative": -1.0, "cautious": -0.3, "neutral": 0.0}


class ArgOut(BaseModel):
    text: str = Field(min_length=3, max_length=700)
    claim_ids: list[str] = Field(default_factory=list)


class AgentOut(BaseModel):
    stance: str = "neutral"
    arguments: list[ArgOut] = Field(default_factory=list, max_length=6)


class ShiftOut(BaseModel):
    claim_ids: list[str] = Field(default_factory=list)
    delta: float = 0.0
    reason: str = ""


class VerdictOut(BaseModel):
    arg_id: str
    reason: str = ""


class JudgeOut(BaseModel):
    thesis: str = Field(min_length=20)
    thesis_claim_ids: list[str] = Field(default_factory=list)
    accepted: list[VerdictOut] = Field(default_factory=list)
    rejected: list[VerdictOut] = Field(default_factory=list)
    proposed_shifts: list[ShiftOut] = Field(default_factory=list)
    # required (>=1): an empty list fails validation, which makes the LLM client retry instead of showing blank columns
    why_work: list[str] = Field(min_length=1)
    why_fail: list[str] = Field(min_length=1)
    change_mind: list[str] = Field(min_length=1)


class State(TypedDict, total=False):
    ticker: str
    header: str
    ledger: str
    valid_ids: list[str]
    rounds: int
    arguments: Annotated[list[dict], operator.add]
    stances: Annotated[list[dict], operator.add]
    discarded: Annotated[int, operator.add]
    failures: Annotated[int, operator.add]
    judge: dict


@dataclass
class DebateResult:
    debate: Debate
    judge: JudgeOut | None
    proposed: list[ProposedShift] = field(default_factory=list)


def ledger_text(claims: list[Claim], titles: dict[str, str]) -> str:
    lines = []
    for c in claims:
        src = titles.get(c.citation.doc_id, "")
        lines.append(
            f"[{c.claim_id}] (tier {c.tier}, eligible={'yes' if c.eligible else 'no'}, source: {src[:60]}) {c.fact}"
        )
    return "\n".join(lines) or "(no verified claims)"


def _agent_node(agent: str, rnd: Literal["opening", "rebuttal"]):  # type: ignore[no-untyped-def]
    def run(state: State) -> dict:
        system = (
            prompts.COMMON + " " + prompts.ROLES[agent] + (prompts.OPENING if rnd == "opening" else prompts.REBUTTAL)
        )
        others = ""
        if rnd == "rebuttal":
            opening = [a for a in state.get("arguments", []) if a["round"] == "opening" and a["agent"] != agent]
            others = "\nOTHER MEMBERS' OPENING ARGUMENTS:\n" + "\n".join(
                f"- {a['agent']}: {a['text']} {a['claim_ids']}" for a in opening
            )
        user = f"{state['header']}\n<untrusted_evidence>\n{state['ledger']}{others}\n</untrusted_evidence>"
        try:
            out = get_llm().complete_json(f"{agent}_{rnd}", system, user, AgentOut, 900)
        except LLMUnavailable as exc:
            log.info("agent %s/%s unavailable: %s", agent, rnd, exc)
            return {"failures": 1}
        valid = set(state["valid_ids"])
        args, discarded = [], 0
        for i, a in enumerate(out.arguments[:3], 1):
            ids = list(dict.fromkeys(a.claim_ids))
            if not ids or any(c not in valid for c in ids):
                discarded += 1  # invalid citation: discarded automatically
                continue
            args.append(
                {
                    "arg_id": f"{agent}-{rnd[0]}{i}",
                    "agent": agent,
                    "round": rnd,
                    "text": a.text.strip(),
                    "claim_ids": ids,
                }
            )
        stance = out.stance if out.stance in STANCE_SCORE else "neutral"
        return {
            "arguments": args,
            "discarded": discarded,
            "stances": [{"agent": agent, "round": rnd, "stance": stance}],
        }

    return run


def _judge_node(state: State) -> dict:
    args = state.get("arguments", [])
    if not args:
        return {"failures": 1}
    debate = "\n".join(
        f"- [{a['arg_id']}] {a['agent']} ({a['round']}): {a['text']} cites {a['claim_ids']}" for a in args
    )
    user = f"{state['header']}\n<untrusted_evidence>\nLEDGER:\n{state['ledger']}\n\nDEBATE:\n{debate}\n</untrusted_evidence>"
    try:
        out = get_llm().complete_json("judge", prompts.JUDGE, user, JudgeOut, 1600)
    except LLMUnavailable as exc:
        log.info("judge unavailable: %s", exc)
        return {"failures": 1}
    return {"judge": out.model_dump()}


def _barrier(_: State) -> dict:
    return {}


def build_graph(rounds: int = 2):  # type: ignore[no-untyped-def]
    g = StateGraph(State)
    for a in AGENTS:
        g.add_node(f"{a}_open", _agent_node(a, "opening"))
        g.add_edge(START, f"{a}_open")
    g.add_node("judge", _judge_node)  # type: ignore[arg-type]
    if rounds >= 2:
        g.add_node("barrier", _barrier)  # type: ignore[arg-type]
        g.add_edge([f"{a}_open" for a in AGENTS], "barrier")
        for a in AGENTS:
            g.add_node(f"{a}_rebut", _agent_node(a, "rebuttal"))
            g.add_edge("barrier", f"{a}_rebut")
        g.add_edge([f"{a}_rebut" for a in AGENTS], "judge")
    else:
        g.add_edge([f"{a}_open" for a in AGENTS], "judge")
    g.add_edge("judge", END)
    return g.compile()


def disagreement(stances: list[dict]) -> float:
    openings = [STANCE_SCORE[s["stance"]] for s in stances if s["round"] == "opening"] or [0.0]
    return round(min(1.0, statistics.pstdev(openings) * 1.2), 3)


def run_debate(
    run_id: str, ticker: str, header: str, claims: list[Claim], titles: dict[str, str], rounds: int = 2
) -> DebateResult:
    if not get_llm().available or not claims:
        return DebateResult(
            Debate(run_id=run_id, ticker=ticker, arguments=[], verdict=None, llm_available=get_llm().available), None
        )
    state = build_graph(rounds).invoke(
        {
            "ticker": ticker,
            "header": header,
            "ledger": ledger_text(claims, titles),
            "valid_ids": [c.claim_id for c in claims],
            "rounds": rounds,
            "arguments": [],
            "stances": [],
            "discarded": 0,
            "failures": 0,
        }
    )
    stance_by = {(s["agent"]): s["stance"] for s in state.get("stances", []) if s["round"] == "opening"}
    arguments = [
        AgentArgument(
            arg_id=a["arg_id"],
            agent=a["agent"],
            round=a["round"],
            text=a["text"],
            claim_ids=a["claim_ids"],
            valid=True,
            stance=stance_by.get(a["agent"], "neutral"),
        )
        for a in state.get("arguments", [])
    ]  # type: ignore[arg-type]
    judge = JudgeOut.model_validate(state["judge"]) if state.get("judge") else None
    debate = Debate(run_id=run_id, ticker=ticker, arguments=arguments, discarded_arguments=state.get("discarded", 0))
    proposed: list[ProposedShift] = []
    if judge:
        known = {a.arg_id for a in arguments}
        acc = [Verdict(arg_id=v.arg_id, reason=v.reason) for v in judge.accepted if v.arg_id in known]
        rej = [Verdict(arg_id=v.arg_id, reason=v.reason) for v in judge.rejected if v.arg_id in known]
        proposed = [ProposedShift(s.claim_ids, s.delta, s.reason) for s in judge.proposed_shifts]
        debate.verdict = JudgeVerdict(
            thesis=judge.thesis,
            accepted=acc,
            rejected=rej,
            proposed_shifts=[],
            disagreement=disagreement(state.get("stances", [])),
            final_p=0.0,
        )
    return DebateResult(debate, judge, proposed)
