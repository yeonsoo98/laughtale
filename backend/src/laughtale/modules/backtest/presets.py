"""자산배분 프리셋. 화면의 선택지와 API 가 같은 정의를 씀 (한 곳에서 관리)."""

NAMES = {
    "yahoo:SPY": "미국 S&P500 (SPY)", "yahoo:QQQ": "나스닥100 (QQQ)", "yahoo:EFA": "선진국 주식 (EFA)",
    "yahoo:EEM": "신흥국 주식 (EEM)", "yahoo:VNQ": "미국 리츠 (VNQ)", "yahoo:AGG": "미국 종합채권 (AGG)",
    "yahoo:IEF": "미 중기국채 (IEF)", "yahoo:TLT": "미 장기국채 (TLT)", "yahoo:SHY": "미 단기국채 (SHY)",
    "yahoo:BIL": "미 초단기국채 (BIL)", "yahoo:TIP": "미 물가연동채 (TIP)", "yahoo:GLD": "금 (GLD)",
    "yahoo:DBC": "원자재 (DBC)", "krx:069500": "KODEX 200", "krx:360750": "TIGER 미국S&P500",
    "krx:411060": "ACE KRX금현물", "krx:148070": "KOSEF 국고채10년", "upbit:KRW-BTC": "비트코인 (원화)", "yahoo:BTC-USD": "비트코인 (BTC-USD)",
    "yahoo:ETH-USD": "이더리움 (ETH-USD)", "yahoo:AAPL": "애플", "yahoo:MSFT": "마이크로소프트", "yahoo:GOOGL": "알파벳",
    "yahoo:AMZN": "아마존", "yahoo:META": "메타", "yahoo:NVDA": "엔비디아", "yahoo:TSLA": "테슬라", "yahoo:ANT": "앤트로픽", "yahoo:SPCX": "스페이스X", "krx:005930": "삼성전자", "krx:000660": "SK하이닉스", "krx:373220": "LG에너지솔루션",
    "krx:207940": "삼성바이오로직스", "krx:005380": "현대차", "cash": "현금",
}

ALL_WEATHER = {"yahoo:SPY": 0.30, "yahoo:TLT": 0.40, "yahoo:IEF": 0.15, "yahoo:GLD": 0.075, "yahoo:DBC": 0.075}

M7 = ["yahoo:AAPL", "yahoo:MSFT", "yahoo:GOOGL", "yahoo:AMZN", "yahoo:META", "yahoo:NVDA", "yahoo:TSLA"]

PRESETS = [
    {"id": "diversified", "name": "다양한 자산 (S&P, 나스닥, 금, 채권, 코인)", "rebalance": "quarterly", "benchmark": "yahoo:SPY",
     "desc": "S&P500 30, 나스닥100 20, 금 15, 미 중기국채 25, 비트코인 10. 비트코인 가격이 2014-09 부터라 그 뒤부터",
     "strategy": {"kind": "fixed", "weights": {"yahoo:SPY": 0.30, "yahoo:QQQ": 0.20, "yahoo:GLD": 0.15, "yahoo:IEF": 0.25,
                                               "yahoo:BTC-USD": 0.10}}},
    {"id": "m7_equal", "name": "미국 빅테크 7 균등", "rebalance": "quarterly", "benchmark": "yahoo:QQQ",
     "desc": "애플, 마이크로소프트, 알파벳, 아마존, 메타, 엔비디아, 테슬라 1/7 씩 (지금 기준 종목이라 생존 편향 있음)",
     "strategy": {"kind": "fixed", "weights": {k: 1 / 7 for k in M7}}},
    {"id": "all_weather", "name": "올웨더 (단순화)", "rebalance": "annual", "benchmark": "yahoo:SPY",
     "desc": "주식 30, 장기채 40, 중기채 15, 금 7.5, 원자재 7.5. 경기와 물가 국면에 고르게 대비",
     "strategy": {"kind": "fixed", "weights": ALL_WEATHER}},
    {"id": "permanent", "name": "영구 포트폴리오", "rebalance": "annual", "benchmark": "yahoo:SPY",
     "desc": "주식, 장기채, 금, 단기채 25씩. 해리 브라운",
     "strategy": {"kind": "fixed", "weights": {"yahoo:SPY": 0.25, "yahoo:TLT": 0.25, "yahoo:GLD": 0.25, "yahoo:SHY": 0.25}}},
    {"id": "sixty_forty", "name": "주식 60, 채권 40", "rebalance": "annual", "benchmark": "yahoo:SPY",
     "desc": "가장 기본적인 자산배분 기준선",
     "strategy": {"kind": "fixed", "weights": {"yahoo:SPY": 0.6, "yahoo:AGG": 0.4}}},
    {"id": "dual_momentum", "name": "듀얼 모멘텀", "rebalance": "monthly", "benchmark": "yahoo:SPY",
     "desc": "미국과 선진국 주식 중 12개월 수익률 1위, 0 이하면 채권 (Antonacci 방식)",
     "strategy": {"kind": "dual_momentum", "risk": ["yahoo:SPY", "yahoo:EFA"], "safe": "yahoo:AGG", "lookback_months": 12}},
    {"id": "momentum_top3", "name": "모멘텀 상위 3", "rebalance": "monthly", "benchmark": "yahoo:SPY",
     "desc": "주식, 채권, 금, 원자재, 리츠 7개 중 6개월 수익률 상위 3개. 하락 중인 몫은 단기채",
     "strategy": {"kind": "momentum", "universe": ["yahoo:SPY", "yahoo:EFA", "yahoo:EEM", "yahoo:TLT", "yahoo:GLD",
                                                    "yahoo:DBC", "yahoo:VNQ"], "top_n": 3, "lookback_months": 6, "safe": "yahoo:SHY"}},
    {"id": "trend_all_weather", "name": "올웨더 + 추세 필터", "rebalance": "monthly", "benchmark": "yahoo:SPY",
     "desc": "올웨더 비중에서 200일 이동평균 아래인 자산은 단기채로",
     "strategy": {"kind": "trend", "weights": ALL_WEATHER, "sma_days": 200, "safe": "yahoo:SHY"}},
    {"id": "inverse_vol", "name": "변동성 역가중", "rebalance": "monthly", "benchmark": "yahoo:SPY",
     "desc": "주식, 장기채, 금, 원자재를 최근 60일 변동성의 역수로",
     "strategy": {"kind": "inverse_vol", "universe": ["yahoo:SPY", "yahoo:TLT", "yahoo:GLD", "yahoo:DBC"], "window": 60}},
    {"id": "kr_three", "name": "원화 3분할 (국내, 미국, 금)", "rebalance": "annual", "benchmark": "krx:069500",
     "desc": "KODEX 200, S&P500, 금 1/3씩. 원화 기준이라 환율 효과 포함",
     "strategy": {"kind": "fixed", "weights": {"krx:069500": 1 / 3, "yahoo:SPY": 1 / 3, "yahoo:GLD": 1 / 3}}},
]
