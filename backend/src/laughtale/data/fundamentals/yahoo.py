"""Yahoo 재무 (yfinance). 미국, 국내 모두 최근 4년 정도. SEC, DART 를 못 쓸 때 대체."""

import math
from datetime import date

import pandas as pd
import yfinance as yf

from laughtale.data.fundamentals.base import Fundamentals, FundamentalsError, merge_years

ROWS = {
    "revenue": (("income_stmt",), ["Total Revenue", "Operating Revenue"]),
    "operating_income": (("income_stmt",), ["Operating Income", "Total Operating Income As Reported"]),
    "net_income": (("income_stmt",), ["Net Income Common Stockholders", "Net Income"]),
    "da": (("cashflow", "income_stmt"), ["Depreciation And Amortization", "Reconciled Depreciation"]),
    "ocf": (("cashflow",), ["Operating Cash Flow"]),
    "capex": (("cashflow",), ["Capital Expenditure"]),
    "dividends_paid": (("cashflow",), ["Cash Dividends Paid"]),
    "equity": (("balance_sheet",), ["Stockholders Equity", "Common Stock Equity"]),
    "total_debt": (("balance_sheet",), ["Total Debt"]),
    "cash": (("balance_sheet",), ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]),
    "shares": (("income_stmt", "balance_sheet"), ["Diluted Average Shares", "Ordinary Shares Number"]),
}
POSITIVE = {"capex", "dividends_paid"}  # 현금 유출은 음수로 오므로 양수로


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def parse_statements(frames: dict[str, pd.DataFrame]) -> dict[date, dict]:
    rows: dict[date, dict] = {}
    for field, (sheets, names) in ROWS.items():
        for sheet in sheets:
            df = frames.get(sheet)
            if df is None or df.empty:
                continue
            name = next((n for n in names if n in df.index), None)
            if name is None:
                continue
            for col, v in df.loc[name].items():
                end = pd.Timestamp(col).date()
                val = _num(v)
                if val is None or rows.setdefault(end, {}).get(field) is not None:
                    continue
                rows[end][field] = abs(val) if field in POSITIVE else val
            break
    return rows


class YahooFundamentals:
    name = "yahoo"

    def annual(self, symbol: str) -> Fundamentals:
        t = yf.Ticker(symbol)
        frames = {"income_stmt": t.income_stmt, "cashflow": t.cashflow, "balance_sheet": t.balance_sheet}
        rows = parse_statements(frames)
        years = merge_years(rows, min_fields=3)
        if not years:
            raise FundamentalsError(f"{symbol}: Yahoo 재무 없음")
        info = {}
        try:
            info = t.info or {}
        except Exception:  # noqa: BLE001  yfinance info 는 자주 실패, 이름과 통화만 쓰므로 무시
            info = {}
        currency = info.get("financialCurrency") or info.get("currency") or ("KRW" if symbol.endswith((".KS", ".KQ")) else "USD")
        shares_now = _num(info.get("sharesOutstanding")) or years[-1].shares
        return Fundamentals(source="yahoo", symbol=symbol, name=info.get("longName") or info.get("shortName") or symbol,
                            currency=currency, years=years, shares_now=shares_now, notes=["Yahoo Finance 재무 (최근 4년 정도)"])
