from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.config import TICKERS
from app.forecast import baseline
from app.ingest.prices import PriceData


def synthetic(days: int = 900, seed: int = 3) -> PriceData:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2022-01-03", periods=days)
    cols = list(TICKERS) + ["NIFTY"]
    close = pd.DataFrame(
        100 * np.cumprod(1 + rng.normal(0.0003, 0.012, (days, len(cols))), axis=0), index=idx, columns=cols
    )
    vol = pd.DataFrame(rng.integers(1_000_000, 2_000_000, (days, len(cols))).astype(float), index=idx, columns=cols)
    return PriceData(close, vol, False, idx[-1])


def test_label_is_future_relative_return_only() -> None:
    d = synthetic()
    ds = baseline.build_dataset(d)
    row = ds[(ds["ticker"] == "TCS")].dropna(subset=["y"]).iloc[100]
    t = row["date"]
    i = d.close.index.get_loc(t)
    stock = d.close["TCS"].iloc[i + baseline.HORIZON] / d.close["TCS"].iloc[i] - 1
    nifty = d.close["NIFTY"].iloc[i + baseline.HORIZON] / d.close["NIFTY"].iloc[i] - 1
    assert row["y"] == float(stock > nifty)
    assert (
        ds[ds["date"] > d.close.index[-baseline.HORIZON - 1]]["y"].isna().all()
    )  # last 20 days have no realised label


def test_features_use_only_past_data() -> None:
    d = synthetic()
    full = baseline.build_dataset(d)
    d2 = PriceData(d.close.iloc[:-30], d.volume.iloc[:-30], False, d.close.index[-31])
    cut = baseline.build_dataset(d2)
    a = full[(full["ticker"] == "INFY") & (full["date"] == d2.close.index[-1])][baseline.FEATURES].iloc[0]
    b = cut[(cut["ticker"] == "INFY") & (cut["date"] == d2.close.index[-1])][baseline.FEATURES].iloc[0]
    pd.testing.assert_series_equal(a, b)  # truncating the future does not change today's features


def test_walk_forward_has_embargo_so_no_label_leaks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every refit may only use rows whose 20-day label was fully realised before its test block starts."""
    train_ends: list[pd.Timestamp] = []
    real_fit = baseline._fit

    def spy(train: pd.DataFrame):  # type: ignore[no-untyped-def]
        train_ends.append(train["date"].max())
        return real_fit(train)

    monkeypatch.setattr(baseline, "_fit", spy)
    data = baseline.build_dataset(synthetic())
    baseline.walk_forward(data)
    labelled = sorted(data.dropna(subset=baseline.FEATURES + ["y"])["date"].unique())
    assert len(train_ends) > 5
    for k, end in enumerate(train_ends):
        block_start = labelled[504 + 21 * k]
        assert labelled.index(end) <= labelled.index(block_start) - baseline.HORIZON - 1, (
            f"refit {k} saw a label from inside its test window"
        )


def test_random_walks_have_no_skill_and_calibration_is_consistent() -> None:
    b = baseline.compute_baseline(synthetic())
    cal = b["calibration"]
    assert 0.23 <= cal["brier"] <= 0.28  # no edge on random data: near the 0.25 coin-flip baseline
    assert cal["naive_brier"] == 0.25 and 0.45 <= cal["hit_rate"] <= 0.56
    assert sum(x["count"] for x in cal["bins"]) <= cal["n_predictions"]
    assert 0 < len(cal["past"]) <= 20 and set(b["priors"]) == set(TICKERS)
    assert all(0 < p < 1 for p in b["priors"].values()) and 0.3 <= b["logit_sd"] <= 0.8
    assert "quantitative prior only" in cal["note"]


def test_logit_sd_widens_with_miscalibration() -> None:
    from app.schemas import Calibration, CalibrationPoint

    def cal(obs: float) -> Calibration:
        return Calibration(
            brier=0.25,
            naive_brier=0.25,
            hit_rate=0.5,
            n_predictions=100,
            past=[],
            note="",
            bins=[CalibrationPoint(bin_low=0.4, bin_high=0.6, mean_predicted=0.5, observed_freq=obs, count=100)],
        )

    assert baseline.logit_sd_from(cal(0.5)) < baseline.logit_sd_from(cal(0.8))
