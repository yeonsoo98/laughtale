"""예측 검증 실행: 가격 → 피처 → 워크포워드 → 평가 → 신호 전략 백테스트 (기준선 2개와 비교)."""

from dataclasses import asdict, dataclass
from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from laughtale.data.prices import get_bars, get_total_return
from laughtale.modules.backtest.metrics import compute
from laughtale.modules.backtest.portfolio import simulate
from laughtale.modules.backtest.service import name_of
from laughtale.modules.backtest.strategies import CASH, Fixed
from laughtale.modules.forecast import models
from laughtale.modules.forecast.evaluate import feature_ic, rolling_hit, score
from laughtale.modules.forecast.features import LABELS, make_features, make_target
from laughtale.modules.forecast.walkforward import WalkForwardConfig, fit_latest, walk_forward

MARKET = {"krx": "krx:069500", "yahoo": "yahoo:SPY", "upbit": "upbit:KRW-BTC"}


@dataclass
class SignalStrategy:
    """미리 계산한 신호(날짜 → 위험 자산 비중)를 백테스트 전략으로. 체결 전날까지의 신호만 씀."""

    signal: pd.Series
    asset: str
    safe: str = CASH
    lookback_days: int = 0

    def assets(self) -> list[str]:
        return [self.asset] + ([self.safe] if self.safe != CASH else [])

    def __call__(self, hist: pd.DataFrame) -> dict[str, float]:
        s = self.signal[: hist.index[-1]]
        w = float(s.iloc[-1]) if len(s) else 0.0
        out = {self.asset: w}
        if self.safe != CASH and w < 1:
            out[self.safe] = 1 - w
        return out


def _series(db: Session, key: str, start: date) -> tuple[pd.Series, pd.Series | None]:
    provider, _, symbol = key.partition(":")
    rows, _adj = get_total_return(db, provider, symbol, start)
    if not rows:
        raise ValueError(f"{name_of(key)} 가격 없음")
    close = pd.Series({pd.Timestamp(d): v for d, v in rows}, dtype=float).sort_index()
    bars = get_bars(db, provider, symbol, start)
    vol = pd.Series({pd.Timestamp(b.date): b.volume for b in bars}, dtype=float).sort_index() if bars else None
    return close, vol


def run(db: Session, key: str, horizon: int = 21, model: str = "logistic", step: int = 63, train_years: float | None = None,
        threshold: float = 0.5, safe: str = CASH, fee_rate: float = 0.001, use_market: bool = True,
        rebalance: str = "monthly", start: date = date(1995, 1, 1)) -> dict:
    models.make(model)  # 이름 확인
    close, vol = _series(db, key, start)
    notes = []
    market_key = MARKET.get(key.split(":", 1)[0])
    market = None
    if use_market and market_key and market_key != key:
        market, _ = _series(db, market_key, start)
        notes.append(f"시장 피처: {name_of(market_key)}")
    X = make_features(close, vol, market)
    fwd = make_target(close, horizon)
    cfg = WalkForwardConfig(horizon=horizon, step=step, model=model,
                            train_window=int(train_years * 252) if train_years else None)
    wf = walk_forward(X, fwd, cfg)
    s = score(wf["prob"], wf["up"], wf["fwd"], horizon, threshold)
    # 기준선: 12개월 수익률 > 0 이면 보유 (단순 추세), 항상 보유
    mom_prob = (X["ret_12m"] > 0).astype(float).reindex(wf.index)
    s_mom = score(mom_prob, wf["up"], wf["fwd"], horizon, 0.5)
    prob_now, asof = fit_latest(X, fwd, cfg)

    panel = pd.DataFrame({key: close})
    if safe != CASH:
        safe_close, _ = _series(db, safe, start)
        panel[safe] = safe_close
        panel = panel.ffill()
    begin = wf.index[0] + pd.Timedelta(days=1)
    sim_args = {"start": begin, "rebalance": rebalance, "fee_rate": fee_rate}
    sig_model = (wf["prob"] > threshold).astype(float)
    r_model = simulate(panel, SignalStrategy(sig_model, key, safe), **sim_args)
    r_mom = simulate(panel, SignalStrategy(mom_prob.astype(float), key, safe), **sim_args)
    r_hold = simulate(panel[[key]], Fixed({key: 1.0}), begin, "none", fee_rate)
    idx = pd.DataFrame({"model": r_model.index, "momentum": r_mom.index, "hold": r_hold.index}).ffill().dropna()
    roll = rolling_hit(wf["prob"], wf["up"], 252, threshold)
    fic = feature_ic(X.reindex(wf.index), wf["fwd"])
    weekly = idx.resample("W-FRI").last().dropna()
    return {
        "key": key, "name": name_of(key), "model": model, "model_label": models.label(model), "horizon": horizon,
        "threshold": threshold, "safe": safe, "safe_name": "현금" if safe == CASH else name_of(safe),
        "start": wf.index[0].date().isoformat(), "end": wf.index[-1].date().isoformat(),
        "score": s, "score_momentum": s_mom,
        "metrics": {k: asdict(compute(idx[k])) for k in ("model", "momentum", "hold")},
        "signal_now": {"prob": prob_now, "asof": asof.date().isoformat()},
        "feature_ic": dict(sorted(fic.items(), key=lambda x: -abs(x[1]))),
        "series": [{"date": d.date().isoformat(), **{k: round(float(v), 5) for k, v in r.items()}} for d, r in weekly.iterrows()],
        "rolling": [{"date": d.date().isoformat(), "hit": round(r["hit"] * 100, 2), "base": round(r["base"] * 100, 2)}
                    for d, r in roll.resample("W-FRI").last().dropna().iterrows()],
        "folds": int(wf["fold"].nunique()), "notes": notes, "labels": LABELS,
    }
