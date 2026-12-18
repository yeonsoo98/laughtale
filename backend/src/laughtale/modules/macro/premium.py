"""김치프리미엄: 같은 물건이 국내에서 해외보다 몇 % 비싼가.

프리미엄 = 국내 원화 가격 / (해외 달러 가격 x 원/달러 환율) - 1
금은 단위를 맞춤: 해외 금 시세는 트로이온스(31.1034768g)당 달러, KRX 는 1g 당 원.
세 가격은 같은 시각이어야 함 (시각이 다르면 그사이 움직임이 프리미엄처럼 보임). 맞추는 방법은 PAIRS 주석.
"""

from dataclasses import dataclass
from datetime import date, timedelta

TROY_OUNCE_G = 31.1034768


def premium(krw_price: float, usd_price: float, usdkrw: float, unit_ratio: float = 1.0) -> float:
    """unit_ratio: 해외 가격 1단위가 국내 몇 단위인가 (금: 1온스 = 31.1034768g)."""
    if krw_price <= 0 or usd_price <= 0 or usdkrw <= 0:
        raise ValueError("가격과 환율은 0보다 커야 함")
    return krw_price / (usd_price / unit_ratio * usdkrw) - 1


@dataclass(frozen=True)
class Pair:
    key: str
    name: str
    krw: tuple[str, str]  # (provider, symbol) 국내 원화 가격
    usd: tuple[str, str]  # 해외 달러 가격
    fx: tuple[str, str]  # 같은 시각 원/달러
    unit_ratio: float
    fx_shift: int  # 국내 날짜 + fx_shift 일의 환율이 같은 시각
    when: str
    sources: str


PAIRS = {
    # 업비트 일봉(KST 09시 시작) 종가와 Coinbase 일봉(UTC 0시 시작) 종가는 같은 순간 (다음 날 UTC 0시).
    # 환율은 그 순간 = 다음 날 UTC 0시 1시간 봉 시가.
    "BTC": Pair("BTC", "비트코인", ("upbit", "KRW-BTC"), ("coinbase", "BTC-USD"), ("yahoo", "KRW=X@00Z"), 1.0, 1,
                "매일 오전 9시 (한국 시간)", "업비트, Coinbase, Yahoo 환율 (개인 확인용 출처)"),
    "ETH": Pair("ETH", "이더리움", ("upbit", "KRW-ETH"), ("coinbase", "ETH-USD"), ("yahoo", "KRW=X@00Z"), 1.0, 1,
                "매일 오전 9시 (한국 시간)", "업비트, Coinbase, Yahoo 환율 (개인 확인용 출처)"),
    # KRX 금 종가(15:30) 와 가장 가까운 해외 금 선물 1시간 봉 (UTC 06시 = 한국 15시), 같은 시각 환율.
    "GOLD": Pair("GOLD", "금", ("datagokr", "1kg"), ("yahoo", "GC=F@06Z"), ("yahoo", "KRW=X@06Z"), TROY_OUNCE_G, 0,
                 "매 영업일 오후 3시 무렵 (한국 시간)", "공공데이터포털 KRX 금시세, Yahoo 금 선물과 환율 (개인 확인용 출처)"),
}


def series(krw: dict[date, float], usd: dict[date, float], fx: dict[date, float], unit_ratio: float = 1.0,
           fx_shift: int = 0) -> list[dict]:
    """날짜별 프리미엄. 세 값이 모두 있는 날만 (환율은 그날 값이 없으면 직전 3일 안의 값)."""
    out = []
    fx_days = sorted(fx)
    for d in sorted(krw):
        if d not in usd:
            continue
        want = d + timedelta(days=fx_shift)
        rate = next((fx[x] for x in reversed(fx_days) if want - timedelta(days=3) <= x <= want), None)
        if rate is None:
            continue
        out.append({"date": d.isoformat(), "premium": premium(krw[d], usd[d], rate, unit_ratio),
                    "krw": krw[d], "usd": usd[d], "fx": rate})
    return out


def summary(rows: list[dict]) -> dict | None:
    """최근 값과 1년 범위 (평균, 최저, 최고)."""
    if not rows:
        return None
    ps = [r["premium"] for r in rows]
    return {"last": rows[-1], "avg": sum(ps) / len(ps), "min": min(ps), "max": max(ps), "days": len(ps)}
