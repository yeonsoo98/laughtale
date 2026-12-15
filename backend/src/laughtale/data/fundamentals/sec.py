"""SEC EDGAR XBRL companyfacts → 연간 재무. 미국 기업(us-gaap)만. 키 불필요, 초당 10회 제한."""

from datetime import date
from functools import lru_cache

import httpx

from laughtale.core.config import get_settings
from laughtale.data.fundamentals.base import (
    AnnualReport,
    Fundamentals,
    FundamentalsError,
    merge_years,
)

DEFAULT_UA = "laughtale-research/0.1 (personal research tool)"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"

# 표준 항목 → 후보 태그 (앞에서부터 먼저 있는 것)
FLOW = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "SalesRevenueServicesNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"],
    "dividends_paid": ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"],
    "shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
}
INSTANT = {
    "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
}
# 차입금: 해마다 장기(유동 포함) 후보 중 처음 있는 묶음 하나 + 단기 항목 합 (회사가 태그를 중간에 바꿈)
DEBT_LONG = [["LongTermDebt"], ["LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities"],
             ["LongTermDebtNoncurrent", "LongTermDebtCurrent"],
             ["LongTermDebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligationsCurrent"]]
DEBT_SHORT = ["ShortTermBorrowings", "CommercialPaper"]


def _client() -> httpx.Client:
    ua = get_settings().sec_user_agent or DEFAULT_UA
    return httpx.Client(headers={"User-Agent": ua, "Accept-Encoding": "gzip"}, timeout=30)


@lru_cache(maxsize=1)
def ticker_map() -> dict[str, tuple[int, str]]:
    """티커 → (CIK, 회사명)."""
    with _client() as c:
        r = c.get(TICKERS_URL)
    r.raise_for_status()
    return {v["ticker"].upper(): (int(v["cik_str"]), v["title"]) for v in r.json().values()}


def _annual_points(fact: dict, flow: bool) -> dict[date, float]:
    """10-K 의 연간 값만: 흐름 항목은 기간 약 1년, 잔액 항목은 기말 시점. 같은 기간은 나중 제출 값."""
    out: dict[date, tuple[str, float]] = {}
    for unit, rows in fact.get("units", {}).items():
        if unit not in ("USD", "shares", "USD/shares"):
            continue
        for x in rows:
            if not str(x.get("form", "")).startswith("10-K"):
                continue
            end = date.fromisoformat(x["end"])
            if flow:
                if "start" not in x:
                    continue
                days = (end - date.fromisoformat(x["start"])).days
                if not 340 <= days <= 380:
                    continue
            filed = x.get("filed", "")
            if end not in out or filed > out[end][0]:
                out[end] = (filed, float(x["val"]))
    return {k: v for k, (_, v) in out.items()}


def _first(gaap: dict, tags: list[str], flow: bool) -> dict[date, float]:
    """후보 태그를 합침: 앞 태그 우선, 빈 해는 다음 태그로 채움 (회사가 중간에 태그를 바꾸는 경우)."""
    merged: dict[date, float] = {}
    for t in tags:
        if t in gaap:
            for d, v in _annual_points(gaap[t], flow).items():
                merged.setdefault(d, v)
    return merged


def parse_companyfacts(data: dict, symbol: str, name: str) -> Fundamentals:
    gaap = data.get("facts", {}).get("us-gaap")
    if not gaap:
        raise FundamentalsError(f"{symbol}: us-gaap 재무 없음 (해외 기업 20-F 등은 미지원)")
    flows = {k: _first(gaap, tags, True) for k, tags in FLOW.items()}
    ends = set(flows["revenue"]) | set(flows["net_income"]) | set(flows["ocf"])
    if not ends:
        raise FundamentalsError(f"{symbol}: 연간 재무 없음")

    def near(points: dict[date, float], end: date) -> float | None:  # 잔액 항목은 기말일이 하루 이틀 다를 수 있음
        best = min(points, key=lambda d: abs((d - end).days), default=None)
        return points[best] if best is not None and abs((best - end).days) <= 7 else None

    inst = {k: _first(gaap, tags, False) for k, tags in INSTANT.items()}
    debt_long = [[_first(gaap, [t], False) for t in group] for group in DEBT_LONG]
    debt_short = [_first(gaap, [t], False) for t in DEBT_SHORT]
    rows: dict[date, dict] = {}
    for end in ends:
        r = {k: v.get(end) for k, v in flows.items()}
        r.update({k: near(v, end) for k, v in inst.items()})
        long_ = None
        for group in debt_long:
            vals = [near(p, end) for p in group]
            if any(v is not None for v in vals):
                long_ = sum(v or 0.0 for v in vals)
                break
        short = [near(p, end) for p in debt_short]
        if long_ is not None or any(v is not None for v in short):
            r["total_debt"] = (long_ or 0.0) + sum(v or 0.0 for v in short)
        rows[end] = r
    years = merge_years(rows, min_fields=3)
    shares_now = None
    dei = data.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding")
    if dei:
        pts = [x for rows_ in dei.get("units", {}).values() for x in rows_]
        if pts:  # 주식 종류가 여러 개면 같은 날짜 값이 여러 줄 → 합 (같은 줄 중복 제출은 최신 하나)
            last = max(x["end"] for x in pts)
            latest: dict[str, tuple[str, float]] = {}
            for x in pts:
                if x["end"] == last:
                    k = str(x.get("frame") or x.get("accn"))
                    latest.setdefault(k, (x.get("filed", ""), float(x["val"])))
            by_filing: dict[str, float] = {}
            for filed, v in latest.values():
                by_filing[filed] = by_filing.get(filed, 0.0) + v
            shares_now = by_filing[max(by_filing)]
    return Fundamentals(source="sec", symbol=symbol, name=name, currency="USD", years=years[-15:], shares_now=shares_now,
                        notes=["SEC EDGAR 10-K (XBRL)", "차입금: 장기차입(유동 포함) + 단기차입, 리스 부채 제외"])


class SecProvider:
    name = "sec"

    def covers(self, symbol: str) -> bool:
        try:
            return symbol.upper().replace(".", "-") in ticker_map()
        except httpx.HTTPError:
            return False

    def annual(self, symbol: str) -> Fundamentals:
        key = symbol.upper().replace(".", "-")
        try:
            cik, name = ticker_map()[key]
        except KeyError:
            raise FundamentalsError(f"SEC 에 없는 티커: {symbol}") from None
        with _client() as c:
            r = c.get(FACTS_URL.format(cik=cik))
        if r.status_code == 404:
            raise FundamentalsError(f"{symbol}: SEC 재무 없음")
        r.raise_for_status()
        return parse_companyfacts(r.json(), symbol.upper(), name)


__all__ = ["AnnualReport", "SecProvider", "parse_companyfacts"]
