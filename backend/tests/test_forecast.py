"""예측 검증: 미래 정보 차단 (피처, 학습 표본), 평가 지표, API (가짜 가격)."""

import numpy as np
import pandas as pd
import pytest

from laughtale.modules.forecast import models, walkforward
from laughtale.modules.forecast.evaluate import score
from laughtale.modules.forecast.features import make_features, make_target
from laughtale.modules.forecast.service import SignalStrategy


def prices(n=1500, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=n)
    return pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.01, n)), index=idx)


def test_features_use_only_past():
    p = prices()
    f1 = make_features(p)
    changed = p.copy()
    changed.iloc[1000:] *= 3  # 미래를 바꿔도
    f2 = make_features(changed)
    pd.testing.assert_frame_equal(f1.iloc[:1000], f2.iloc[:1000])  # 과거 피처는 그대로
    t = make_target(p, 21)
    assert t.iloc[-21:].isna().all() and t.iloc[0] == pytest.approx(p.iloc[21] / p.iloc[0] - 1)


def test_walk_forward_trains_only_on_known_labels(monkeypatch):
    p = prices()
    X, fwd = make_features(p), make_target(p, 21)
    seen = []
    real = models.make

    class Spy:
        def __init__(self):
            self.m = real("logistic")

        def fit(self, x, y):
            self.n = len(x)
            return self.m.fit(x, y)

        def predict_proba(self, x):
            seen.append(self.n)
            return self.m.predict_proba(x)

    monkeypatch.setattr(walkforward.models, "make", lambda name: Spy())
    cfg = walkforward.WalkForwardConfig(horizon=21, step=100, min_train=500)
    res = walkforward.walk_forward(X, fwd, cfg)
    Xc = X.dropna()
    for fold, n_train in zip(res["fold"].unique(), seen, strict=True):
        i = Xc.index.get_loc(fold)
        # 학습 표본 마지막 = i - h (그 표본의 라벨이 i 일 종가로 확정), 그 뒤 표본은 없음
        assert n_train <= i - 21 + 1
        assert res.loc[res["fold"] == fold].index.min() == fold


def test_score_detects_no_edge_and_edge():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2010-01-01", periods=3000)
    fwd = pd.Series(rng.normal(0.005, 0.04, 3000), index=idx)
    up = (fwd > 0).astype(float)
    noise = score(pd.Series(rng.random(3000), index=idx), up, fwd, 21)
    assert noise["p_value"] > 0.05 and noise["n_eff"] == 3000 // 21
    perfect = score(up * 0.8 + 0.1, up, fwd, 21)
    assert perfect["hit"] == 1.0 and perfect["p_value"] < 0.01 and perfect["auc"] == 1.0


def test_signal_strategy_uses_previous_day():
    idx = pd.bdate_range("2024-01-01", periods=5)
    s = SignalStrategy(pd.Series([1, 0, 1, 0, 1], index=idx, dtype=float), "A", safe="B")
    hist = pd.DataFrame(index=idx[:2])  # 체결일 = idx[2], 전날 = idx[1]
    assert s(hist) == {"A": 0.0, "B": 1.0}


def test_forecast_api(client, monkeypatch):
    from laughtale.core.types import Bar
    from laughtale.modules.forecast import service
    from tests.test_portfolio_api import login

    p = prices(1400)
    monkeypatch.setattr(service, "get_total_return", lambda db, prov, sym, start, end=None: ([(d.date(), v) for d, v in p.items()], True))
    monkeypatch.setattr(service, "get_bars", lambda db, prov, sym, start, end=None: [
        Bar(date=d.date(), open=v, high=v, low=v, close=v, volume=1000 + i % 7) for i, (d, v) in enumerate(p.items())])
    login(client, "fc_user")
    assert {m["id"] for m in client.get("/api/forecast/models").json()} >= {"logistic", "gbm"}
    r = client.post("/api/forecast/walkforward", json={"key": "yahoo:FAKE", "step": 126, "save": True})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["score"]["n"] > 0 and 0 <= out["signal_now"]["prob"] <= 1
    assert set(out["metrics"]) == {"model", "momentum", "hold"} and out["record_id"]
    assert out["page"]["insights"][0].startswith("판단:")
    assert client.get("/api/leaders").json()["ready"] is False
