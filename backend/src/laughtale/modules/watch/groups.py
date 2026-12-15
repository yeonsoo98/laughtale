"""관심 종목 추천 묶음. (provider, symbol, 이름, 자산군). manual 은 비상장 (시세 없음, 상장하면 티커로 교체)."""

GROUPS = {
    "us_tech": {
        "name": "미국 기술주 (빅테크 7 + 반도체, 소프트웨어)",
        "items": [
            ("yahoo", "AAPL", "애플", "equity"), ("yahoo", "MSFT", "마이크로소프트", "equity"),
            ("yahoo", "GOOGL", "알파벳", "equity"), ("yahoo", "AMZN", "아마존", "equity"),
            ("yahoo", "META", "메타", "equity"), ("yahoo", "NVDA", "엔비디아", "equity"),
            ("yahoo", "TSLA", "테슬라", "equity"), ("yahoo", "AVGO", "브로드컴", "equity"),
            ("yahoo", "AMD", "AMD", "equity"), ("yahoo", "MU", "마이크론", "equity"),
            ("yahoo", "SNDK", "샌디스크", "equity"), ("yahoo", "PLTR", "팔란티어", "equity"),
        ],
    },
    "private": {
        "name": "비상장 관심 (시세 없음)",
        "items": [("manual", "ANTHROPIC", "앤트로픽 (비상장)", "equity"), ("manual", "SPACEX", "스페이스X (비상장)", "equity")],
    },
    "kr_large": {
        "name": "국내 대형주 5",
        "items": [
            ("krx", "005930", "삼성전자", "equity"), ("krx", "000660", "SK하이닉스", "equity"),
            ("krx", "373220", "LG에너지솔루션", "equity"), ("krx", "207940", "삼성바이오로직스", "equity"),
            ("krx", "005380", "현대차", "equity"),
        ],
    },
    "multi_asset": {
        "name": "자산군 대표 (주식, 채권, 금, 코인)",
        "items": [
            ("yahoo", "SPY", "미국 S&P500 (SPY)", "etf"), ("yahoo", "QQQ", "나스닥100 (QQQ)", "etf"),
            ("yahoo", "TLT", "미 장기국채 (TLT)", "etf"), ("yahoo", "IEF", "미 중기국채 (IEF)", "etf"),
            ("yahoo", "GLD", "금 (GLD)", "etf"), ("upbit", "KRW-BTC", "비트코인", "crypto"),
            ("upbit", "KRW-ETH", "이더리움", "crypto"),
        ],
    },
}
