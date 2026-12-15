"""여러 자산 포트폴리오 백테스트 (일 단위 시뮬레이션).

- 리밸런싱일(매월, 분기, 반기, 연 첫 거래일)에 전략이 목표 비중을 정하고 그날 종가에 체결
- 전략에는 체결일 '전날'까지의 가격만 넘김 → 미래 참조가 구조적으로 불가능
- 월 적립: 매월 첫 거래일에 현금 투입. 리밸런싱일이 아니면 그 현금만 목표 비중대로 매수 (매도 없음)
- 수수료: 거래 금액 x fee_rate (매매 수수료 + 호가 차이 근사). 세금은 반영하지 않음
- 지수(index)는 시간가중: 적립금 효과를 빼고 전략 자체의 수익만
"""

from dataclasses import dataclass

import pandas as pd

from laughtale.modules.backtest.strategies import CASH

REBALANCE_MONTHS = {"none": None, "monthly": 1, "quarterly": 3, "semiannual": 6, "annual": 12}


@dataclass
class SimResult:
    value: pd.Series         # 평가액
    index: pd.Series         # 시간가중 지수 (시작 1)
    contributed: pd.Series   # 누적 투입금
    targets: list[tuple[pd.Timestamp, dict[str, float]]]  # 리밸런싱마다 목표 비중
    last_weights: dict[str, float]  # 마지막 날 실제 비중 (현금 포함)
    turnover_per_year: float  # 연평균 회전율 (거래 금액 / 평가액)
    fees: float
    rebalances: int


def first_tradable(prices: pd.DataFrame, lookback_days: int) -> pd.Timestamp:
    """모든 자산 가격이 있고 전략 관찰 기간이 확보된 첫날."""
    first = max(prices[c].first_valid_index() for c in prices.columns)
    return first + pd.Timedelta(days=lookback_days)


def simulate(prices: pd.DataFrame, strategy, start: pd.Timestamp | None = None, rebalance: str = "monthly",
             fee_rate: float = 0.001, initial: float = 10_000_000.0, monthly: float = 0.0) -> SimResult:
    if rebalance not in REBALANCE_MONTHS:
        raise ValueError(f"리밸런싱 주기: {', '.join(REBALANCE_MONTHS)}")
    prices = prices.sort_index().ffill()
    earliest = first_tradable(prices, strategy.lookback_days)
    begin = max(earliest, start) if start is not None else earliest
    pos = prices.index.searchsorted(begin)
    pos = max(pos, 1)  # 전날 데이터가 최소 하루는 있어야 함
    if pos >= len(prices.index):
        raise ValueError("시작일 이후 데이터 없음 (자산 상장일, 관찰 기간 확인)")
    dates = prices.index[pos:]
    step = REBALANCE_MONTHS[rebalance]
    cols = list(prices.columns)

    units = dict.fromkeys(cols, 0.0)
    cash = 0.0
    target: dict[str, float] = {}
    targets: list[tuple[pd.Timestamp, dict[str, float]]] = []
    values, idx, contrib = [], [], []
    total_in, fees, traded = 0.0, 0.0, 0.0
    prev_v, prev_i = None, 1.0

    def worth(px) -> float:
        return cash + sum(units[c] * px[c] for c in cols)

    def rebalance_to(w: dict[str, float], px) -> None:
        nonlocal cash, fees, traded
        v = worth(px)
        trade = sum(abs(v * w.get(c, 0.0) / px[c] - units[c]) * px[c] for c in cols)
        fee = trade * fee_rate
        v_net = v - fee
        for c in cols:
            units[c] = v_net * w.get(c, 0.0) / px[c]
        cash = v_net - sum(units[c] * px[c] for c in cols)
        fees += fee
        traded += trade

    def buy_with_cash(w: dict[str, float], px) -> None:
        nonlocal cash, fees, traded
        tot = sum(w.values())
        if tot <= 0 or cash <= 0:
            return
        spend = cash * min(tot, 1.0)
        fee = spend * fee_rate
        for c, x in w.items():
            units[c] += (spend - fee) * (x / tot) / px[c]
        cash -= spend
        fees += fee
        traded += spend

    for i, t in enumerate(dates):
        px = prices.loc[t]
        hist = prices.iloc[: pos + i]  # 체결일 전날까지
        flow = 0.0
        new_month = i == 0 or t.month != dates[i - 1].month
        if i == 0:
            flow = initial
        elif new_month and monthly > 0:
            flow = monthly
        cash += flow
        total_in += flow
        do_rebal = i == 0 or (step is not None and new_month and (t.month - 1) % step == 0)
        if do_rebal:
            target = _clean(strategy(hist), cols)
            targets.append((t, target))
            rebalance_to(target, px)
        elif flow > 0:
            buy_with_cash(target, px)
        v = worth(px)
        cur_i = (v / initial) if i == 0 else prev_i * ((v - flow) / prev_v if prev_v else 1.0)
        values.append(v)
        idx.append(cur_i)
        contrib.append(total_in)
        prev_v, prev_i = v, cur_i

    last_px = prices.loc[dates[-1]]
    v_last = values[-1]
    last_w = {c: units[c] * last_px[c] / v_last for c in cols if units[c] > 0} if v_last else {}
    if v_last and abs(cash) / v_last > 1e-6:
        last_w[CASH] = cash / v_last
    years = max((dates[-1] - dates[0]).days / 365.25, 1e-9)
    avg_v = sum(values) / len(values)
    return SimResult(
        value=pd.Series(values, index=dates), index=pd.Series(idx, index=dates),
        contributed=pd.Series(contrib, index=dates), targets=targets, last_weights=last_w,
        turnover_per_year=traded / avg_v / years if avg_v else 0.0, fees=fees, rebalances=len(targets),
    )


def _clean(w: dict[str, float], cols: list[str]) -> dict[str, float]:
    out = {k: float(v) for k, v in w.items() if k in cols and v > 1e-12}
    tot = sum(out.values())
    if tot > 1.0 + 1e-9:
        out = {k: v / tot for k, v in out.items()}
    return out


def to_base_currency(series: dict[str, pd.Series], currencies: dict[str, str], fx: pd.Series | None,
                     base: str = "KRW") -> pd.DataFrame:
    """종목별 가격(현지 통화) → 기준 통화 가격 표. fx: 원/달러 (USDKRW). 날짜는 합집합 후 직전 값 유지."""
    idx = sorted(set().union(*[s.index for s in series.values()]))
    panel = pd.DataFrame(dict(series.items())).reindex(idx).ffill()  # 휴장일은 직전 현지 가격, 환율은 그날 값
    if fx is not None:
        f = fx.reindex(fx.index.union(panel.index)).ffill().reindex(panel.index)
        for k, ccy in currencies.items():
            if base == "KRW" and ccy == "USD":
                panel[k] = panel[k] * f
            elif base == "USD" and ccy == "KRW":
                panel[k] = panel[k] / f
    return panel
