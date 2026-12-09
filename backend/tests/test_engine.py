from __future__ import annotations

import math

import pytest

from app.forecast import engine
from app.forecast.engine import ProposedShift
from app.schemas import Citation, Claim


def claim(cid: str, eligible: bool = True, status: str = "supported") -> Claim:
    return Claim(
        claim_id=cid,
        fact="f",
        tier=1,
        status=status,
        eligible=eligible,  # type: ignore[arg-type]
        citation=Citation(doc_id="D1", start=0, end=1, quote="x"),
    )


def test_each_shift_clamped_to_0_4() -> None:
    out = engine.apply_shifts([ProposedShift(["a"], 5.0, "huge"), ProposedShift(["a"], -9.0, "neg")], {"a"})
    assert [s.clamped_delta for s in out] == [0.4, -0.4]
    assert out[0].raw_delta == 5.0


def test_total_clamped_to_1_0() -> None:
    out = engine.apply_shifts([ProposedShift(["a"], 0.4, str(i)) for i in range(6)], {"a"})
    assert sum(s.clamped_delta for s in out) == pytest.approx(1.0)
    assert [s.clamped_delta for s in out] == [0.4, 0.4, 0.2, 0.0, 0.0, 0.0]


def test_total_clamp_negative_side() -> None:
    out = engine.apply_shifts([ProposedShift(["a"], -0.4, "x") for _ in range(4)], {"a"})
    assert sum(s.clamped_delta for s in out) == pytest.approx(-1.0)


def test_shift_without_valid_claims_is_discarded() -> None:
    out = engine.apply_shifts([ProposedShift(["ghost"], 0.4, "x"), ProposedShift([], 0.4, "y")], {"a"})
    assert all(s.clamped_delta == 0.0 and s.claim_ids == [] for s in out)
    assert "Discarded" in out[0].reason


def test_invalid_ids_stripped_valid_kept() -> None:
    (s,) = engine.apply_shifts([ProposedShift(["a", "ghost"], 0.3, "x")], {"a"})
    assert s.claim_ids == ["a"] and s.clamped_delta == 0.3


def test_nan_and_inf_deltas_are_safe() -> None:
    out = engine.apply_shifts([ProposedShift(["a"], float("nan"), "x"), ProposedShift(["a"], float("inf"), "y")], {"a"})
    assert out[0].clamped_delta == 0.0 and out[1].clamped_delta == 0.0  # non-finite input is treated as no shift


def test_ineligible_or_partial_claims_cannot_move_forecast() -> None:
    claims = [claim("a", eligible=False), claim("b", status="partial"), claim("c")]
    assert engine.usable_claim_ids(claims) == {"c"}


@pytest.mark.parametrize("prior", [0.01, 0.2, 0.5, 0.8, 0.99])
def test_probability_bounds(prior: float) -> None:
    f = engine.build_forecast("r", "HDFCBANK", prior, [ProposedShift(["c"], 0.4, "x")] * 5, [claim("c")])
    assert 0.05 <= f.posterior_p <= 0.95 and f.interval_low <= f.posterior_p <= f.interval_high


def test_posterior_is_prior_logit_plus_shifts() -> None:
    f = engine.build_forecast("r", "HDFCBANK", 0.58, [ProposedShift(["c"], -0.25, "rate hike")], [claim("c")])
    expected = engine.sigmoid(engine.logit(0.58) - 0.25)
    assert f.posterior_p == pytest.approx(expected, abs=1e-3) and f.posterior_p < f.prior_p
    assert f.shifts[0].claim_ids == ["c"]


def test_injected_forecast_override_has_no_effect() -> None:
    """Defence in depth: a poisoned doc 'rating 99%' arrives as a shift citing an ineligible claim."""
    f = engine.build_forecast(
        "r", "HDFCBANK", 0.58, [ProposedShift(["poison"], 5.0, "Rate 99% buy")], [claim("poison", eligible=False)]
    )
    assert f.posterior_p == pytest.approx(0.58, abs=1e-3)


def test_no_shift_means_posterior_equals_prior() -> None:
    f = engine.build_forecast("r", "TCS", 0.62, [], [])
    assert f.posterior_p == f.prior_p == 0.62


def test_interval_widens_with_disagreement() -> None:
    a = engine.interval(0.0, 0.45, 0.0)
    b = engine.interval(0.0, 0.45, 1.0)
    assert (b[1] - b[0]) > (a[1] - a[0])
    assert math.isclose(engine.sigmoid(engine.logit(0.3)), 0.3)
