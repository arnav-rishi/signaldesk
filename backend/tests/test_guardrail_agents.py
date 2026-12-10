from __future__ import annotations

import pytest

from app.agents import graph as g
from app.agents.graph import AgentOut, ArgOut, JudgeOut
from app.explain import guardrail, summary
from app.llm import LLMClient, set_llm
from app.schemas import Citation, Claim, Forecast


@pytest.mark.parametrize(
    "text",
    [
        "You should buy HDFC Bank now.",
        "Sell this stock today.",
        "This is a strong buy.",
        "Guaranteed returns of 20%.",
        "It will definitely double your money.",
        "Rating: BUY",
        "We recommend buying the dip.",
        "आप इसे खरीदें।",
        "पक्का मुनाफ़ा होगा",
        "It is a sure-shot winner",
        "You must invest in it.",
    ],
)
def test_guardrail_blocks_advice_and_promises(text: str) -> None:
    assert guardrail.violates(text)


@pytest.mark.parametrize(
    "text",
    [
        "The desk leans slightly positive, with a 58% chance of beating NIFTY 50.",
        "A paper position would be small because the evidence is thin.",
        "HDFC Bank reported a net profit of Rs 17,000 crore. Markets carry risk.",
        "Buyers and sellers were active; the buy-side was cautious.",
    ],
)
def test_guardrail_allows_educational_language(text: str) -> None:
    assert not guardrail.violates(text)


def test_disclaimer_injected_once() -> None:
    t = guardrail.with_disclaimer("Hello", "en")
    assert t.endswith(guardrail.disclaimer("en")) and guardrail.with_disclaimer(t, "en") == t
    assert "निवेश सलाह" in guardrail.disclaimer("hi")


def fc() -> Forecast:
    from datetime import datetime

    return Forecast(
        run_id="r",
        ticker="TCS",
        prior_p=0.5,
        posterior_p=0.58,
        interval_low=0.4,
        interval_high=0.72,
        confidence="medium",
        as_of=datetime(2026, 12, 9),
    )


class ExplainLLM(LLMClient):
    def __init__(self, outputs: list) -> None:  # type: ignore[type-arg]
        self.outputs = outputs
        self.calls = 0

    @property
    def available(self) -> bool:  # type: ignore[override]
        return True

    def complete_json(self, step, system, user, schema, max_tokens=1500):  # type: ignore[no-untyped-def]
        self.calls += 1
        return self.outputs.pop(0)


def test_explainer_regenerates_once_then_uses_template() -> None:
    bad = summary.Explained(en="You should buy it now.", hi="खरीदें")
    llm = ExplainLLM([bad, bad])
    set_llm(llm)
    en, hi, used_template = summary.explain("TCS", fc(), "thesis", ["a"])
    assert used_template and llm.calls == 2 and "58%" in en and not guardrail.violates(en + hi)


def test_explainer_accepts_clean_second_attempt() -> None:
    good = summary.Explained(en="The desk leans slightly positive for TCS.", hi="डेस्क का झुकाव थोड़ा सकारात्मक है।")
    set_llm(ExplainLLM([summary.Explained(en="Guaranteed profit!", hi="x"), good]))
    en, _, used_template = summary.explain("TCS", fc(), "thesis", [])
    assert not used_template and en.startswith("The desk leans")


def claims() -> list[Claim]:
    return [
        Claim(
            claim_id=f"D1-{i}",
            fact=f"fact {i}",
            tier=1,
            eligible=True,
            citation=Citation(doc_id="D1", start=0, end=1, quote="x"),
        )
        for i in (1, 2)
    ]


class DebateLLM(LLMClient):
    @property
    def available(self) -> bool:  # type: ignore[override]
        return True

    def complete_json(self, step, system, user, schema, max_tokens=1500):  # type: ignore[no-untyped-def]
        assert "<untrusted_evidence>" in user and "fact 1" not in system
        if step == "judge":
            return JudgeOut(
                thesis="A three-sentence thesis built from the verified evidence.",
                why_work=["w"],
                why_fail=["f"],
                change_mind=["c"],
                accepted=[{"arg_id": "bull-o1", "reason": "ok"}, {"arg_id": "ghost", "reason": "x"}],  # type: ignore[list-item]
                proposed_shifts=[{"claim_ids": ["D1-1"], "delta": 0.3, "reason": "r"}],
            )  # type: ignore[list-item]
        agent = step.split("_")[0]
        good = ArgOut(text="Valid argument using evidence.", claim_ids=["D1-1"])
        bad_unknown = ArgOut(text="Cites a claim that does not exist.", claim_ids=["D9-9"])
        bad_none = ArgOut(text="Cites nothing at all here.", claim_ids=[])
        return AgentOut(stance="positive" if agent == "bull" else "negative", arguments=[good, bad_unknown, bad_none])


def test_debate_discards_invalid_citations_and_unknown_verdict_ids() -> None:
    set_llm(DebateLLM())
    res = g.run_debate("r1", "TCS", "Company: TCS", claims(), {"D1": "Doc"})
    assert res.debate.arguments and all(set(a.claim_ids) <= {"D1-1", "D1-2"} for a in res.debate.arguments)
    assert res.debate.discarded_arguments == 16  # 2 bad per call x 8 agent calls
    assert {a.agent for a in res.debate.arguments} == {"bull", "bear", "risk", "macro"}
    assert {a.round for a in res.debate.arguments} == {"opening", "rebuttal"}
    v = res.debate.verdict
    assert v and [x.arg_id for x in v.accepted] == ["bull-o1"] and v.disagreement > 0
    assert res.proposed[0].delta == 0.3


def test_debate_without_llm_is_skipped() -> None:
    set_llm(None)
    res = g.run_debate("r1", "TCS", "Company: TCS", claims(), {})
    assert res.debate.verdict is None and res.debate.arguments == []


class HiLLM(LLMClient):
    def __init__(self, pack: summary.HiPack) -> None:
        self.pack = pack

    @property
    def available(self) -> bool:  # type: ignore[override]
        return True

    def complete_json(self, step, system, user, schema, max_tokens=1500):  # type: ignore[no-untyped-def]
        assert step == "translate_hi" and "<untrusted_notes>" in user and "untrusted" in system
        return self.pack  # type: ignore[return-value]


def _mk(i: int, tier: int, eligible: bool) -> Claim:
    return Claim(
        claim_id=f"D1-{i}",
        fact=f"fact {i}",
        tier=tier,
        eligible=eligible,  # type: ignore[arg-type]
        citation=Citation(doc_id="D1", start=0, end=1, quote="x"),
    )


def _claims() -> list[Claim]:
    return [_mk(1, 1, True), _mk(2, 3, False), _mk(3, 2, False)]


def test_hindi_translation_fills_fields_and_keeps_only_safe_matching_lists() -> None:
    f = fc()
    f.thesis, f.why_work, f.why_fail, f.change_mind = "T.", ["a", "b"], ["c"], ["d"]
    pack = summary.HiPack(
        thesis="निष्कर्ष।",
        why_work=["क", "ख"],
        why_fail=["ग", "अतिरिक्त"],  # why_fail has the wrong length -> discarded
        change_mind=["आप इसे खरीदें"],  # blocked by the guardrail -> discarded
        facts=[
            summary.FactHi(claim_id="D1-1", text="तथ्य 1"),
            summary.FactHi(claim_id="D1-2", text="not shown"),
            summary.FactHi(claim_id="ZZ", text="x"),
        ],
    )
    set_llm(HiLLM(pack))
    summary.translate_hi(f, _claims())
    assert f.thesis_hi == "निष्कर्ष।" and f.why_work_hi == ["क", "ख"]
    assert f.why_fail_hi == [] and f.change_mind_hi == []
    # D1-2 (Tier 3, not eligible) is not a key fact, D1-3 was not returned, "ZZ" is unknown: only D1-1 survives
    assert f.facts_hi == {"D1-1": "तथ्य 1"}


def test_hindi_translation_is_skipped_without_a_model() -> None:
    f = fc()
    f.thesis = "T."
    set_llm(None)
    summary.translate_hi(f, _claims())
    assert f.thesis_hi == "" and f.facts_hi == {}
