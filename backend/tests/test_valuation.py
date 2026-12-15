"""가치평가: 재무 파싱 (SEC, Yahoo, DART 형식), DCF, 분할 보정, 분석 API (가짜 데이터)."""

from datetime import date

import pandas as pd
import pytest

from laughtale.data.fundamentals.base import AnnualReport, Fundamentals
from laughtale.data.fundamentals.dart import parse_statement
from laughtale.data.fundamentals.sec import parse_companyfacts
from laughtale.data.fundamentals.yahoo import parse_statements
from laughtale.modules.valuation import dcf as dcfm
from laughtale.modules.valuation.metrics import history_band, multiples, split_adjusted_shares


def _flow(vals: dict[int, float], form="10-K"):
    return {"units": {"USD": [{"start": f"{y - 1}-10-01", "end": f"{y}-09-30", "val": v, "form": form, "filed": f"{y}-11-01"}
                              for y, v in vals.items()]}}


def _inst(vals: dict[int, float]):
    return {"units": {"USD": [{"end": f"{y}-09-30", "val": v, "form": "10-K", "filed": f"{y}-11-01"} for y, v in vals.items()]}}


def test_sec_parse_merges_tags_and_skips_quarters():
    facts = {"facts": {"us-gaap": {
        "SalesRevenueNet": _flow({2015: 80.0}),
        "Revenues": _flow({2016: 90.0, 2017: 100.0}),
        "NetIncomeLoss": _flow({2015: 8.0, 2016: 9.0, 2017: 10.0}),
        "NetCashProvidedByUsedInOperatingActivities": _flow({2015: 12.0, 2016: 13.0, 2017: 15.0}),
        "PaymentsToAcquirePropertyPlantAndEquipment": _flow({2017: 3.0}),
        "StockholdersEquity": _inst({2017: 50.0}),
        "LongTermDebt": _inst({2016: 20.0}),
        "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities": _inst({2017: 22.0}),
        "CommercialPaper": _inst({2017: 1.0}),
        "OperatingIncomeLoss": {"units": {"USD": [  # 분기 값은 버려야 함
            {"start": "2017-07-01", "end": "2017-09-30", "val": 3.0, "form": "10-K", "filed": "2017-11-01"}]}},
    }, "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2017-10-20", "val": 6.0, "frame": "A", "filed": "2017-11-01"},
        {"end": "2017-10-20", "val": 4.0, "frame": "B", "filed": "2017-11-01"}]}}}}}
    f = parse_companyfacts(facts, "TEST", "Test Co")
    assert [y.fiscal_year for y in f.years] == [2015, 2016, 2017]
    assert [y.revenue for y in f.years] == [80.0, 90.0, 100.0]  # 태그가 바뀌어도 이어짐
    last = f.years[-1]
    assert last.fcf == 12.0 and last.operating_income is None and last.equity == 50.0
    assert f.years[1].total_debt == 20.0 and last.total_debt == 23.0  # 해마다 다른 태그 + 단기차입
    assert f.shares_now == 10.0  # 주식 종류 둘 합


def test_yahoo_parse_statements():
    cols = [pd.Timestamp("2024-12-31"), pd.Timestamp("2023-12-31")]
    frames = {
        "income_stmt": pd.DataFrame({cols[0]: [100.0, 20.0, 15.0], cols[1]: [90.0, 18.0, None]},
                                    index=["Total Revenue", "Operating Income", "Net Income"]),
        "cashflow": pd.DataFrame({cols[0]: [30.0, -10.0], cols[1]: [25.0, -9.0]}, index=["Operating Cash Flow", "Capital Expenditure"]),
        "balance_sheet": pd.DataFrame({cols[0]: [200.0]}, index=["Stockholders Equity"]),
    }
    rows = parse_statements(frames)
    assert rows[date(2024, 12, 31)]["capex"] == 10.0 and rows[date(2024, 12, 31)]["net_income"] == 15.0
    assert "net_income" not in rows[date(2023, 12, 31)]


def test_dart_parse_statement():
    items = [
        {"account_id": "ifrs-full_Revenue", "thstrm_amount": "1,000", "frmtrm_amount": "900", "bfefrmtrm_amount": "800"},
        {"account_id": "ifrs-full_ProfitLossAttributableToOwnersOfParent", "thstrm_amount": "100", "frmtrm_amount": "-", "bfefrmtrm_amount": "70"},
        {"account_id": "ifrs-full_ProfitLoss", "thstrm_amount": "110", "frmtrm_amount": "95", "bfefrmtrm_amount": "75"},
        {"account_id": "ifrs-full_PurchaseOfPropertyPlantAndEquipment", "thstrm_amount": "-50", "frmtrm_amount": "-40", "bfefrmtrm_amount": ""},
        {"account_id": "ifrs-full_ShortTermBorrowings", "thstrm_amount": "30"},
        {"account_id": "dart_BondsIssued", "thstrm_amount": "20"},
    ]
    out = parse_statement(items, 2024)
    assert out[2024]["revenue"] == 1000 and out[2022]["revenue"] == 800
    assert out[2024]["net_income"] == 100 and out[2023]["net_income"] == 95  # 지배주주 값 없으면 전체 순이익
    assert out[2024]["capex"] == 50 and out[2024]["total_debt"] == 50


def test_dcf_growth_path_and_reverse():
    path = dcfm.growth_path(0.10, 0.02, years=10, high_years=5)
    assert path[:5] == [0.10] * 5 and path[4] > path[5] > path[-1] > 0.02
    v = dcfm.dcf(100, path, 0.09, 0.02, net_debt=50, shares=10).per_share
    g = dcfm.implied_growth(v, 100, 0.09, 0.02, 50, 10)
    assert g == pytest.approx(0.10, abs=1e-6)  # 역DCF 는 DCF 의 역함수
    grid = dcfm.sensitivity(100, 0.10, [0.08, 0.09], [0.02, 0.09], 50, 10)
    assert len(grid) == 4 and grid[-1]["value"] is None  # 할인율 <= 영구성장률은 빈칸
    assert grid[0]["value"] > grid[2]["value"]  # 할인율 높으면 가치 낮음


def test_split_adjusted_shares_uses_later_splits_only():
    splits = [(date(2014, 6, 9), 7.0), (date(2020, 8, 31), 4.0)]
    now = 14.5e9
    assert split_adjusted_shares(6.6e9, date(2012, 9, 29), splits, now) == pytest.approx(26.4e9)  # 7:1 은 이미 반영, 4:1 만
    assert split_adjusted_shares(0.94e9, date(2012, 9, 29), splits, now) == pytest.approx(26.32e9)  # 둘 다 미반영
    assert split_adjusted_shares(15e9, date(2024, 9, 28), splits, now) == 15e9
    assert split_adjusted_shares(None, date(2024, 9, 28), splits, now) == now


def test_multiples_and_band():
    y = AnnualReport(2024, date(2024, 12, 31), revenue=1000, operating_income=200, net_income=100, ocf=150, capex=50,
                     da=30, equity=500, total_debt=200, cash=100, shares=10, dividends_paid=20)
    m = multiples(y, price=150, shares=10)
    assert m.per == 15 and m.pbr == 3 and m.enterprise_value == 1600 and m.ev_ebitda == pytest.approx(1600 / 230)
    assert m.fcf_yield == pytest.approx(100 / 1500)
    f = Fundamentals("sec", "T", "T", "USD", years=[y])
    band = history_band(f, {date(2024, 12, 31): 120.0}, shares_now=10)
    assert band["per"]["median"] == 12


@pytest.fixture
def fake_valuation(monkeypatch):
    from laughtale.core.types import Bar
    from laughtale.modules.valuation import service

    years = [AnnualReport(y, date(y, 12, 31), revenue=1000 * 1.1 ** i, operating_income=200, net_income=100 * 1.1 ** i,
                          ocf=150 * 1.1 ** i, capex=50, da=30, equity=500, total_debt=200, cash=100, shares=10)
             for i, y in enumerate(range(2019, 2025))]
    f = Fundamentals("sec", "FAKE", "Fake Corp", "USD", years=years, shares_now=10)
    monkeypatch.setattr(service, "get_fundamentals", lambda db, key, refresh=False: f)
    days = pd.bdate_range("2019-01-01", "2025-06-30")
    monkeypatch.setattr(service, "get_bars", lambda db, p, s, start, end=None: [
        Bar(date=d.date(), open=1, high=1, low=1, close=100 + i * 0.05, volume=1) for i, d in enumerate(days) if d.date() >= start])
    monkeypatch.setattr(service, "splits", lambda symbol: [])


def test_valuation_api(client, fake_valuation):
    from tests.test_portfolio_api import login

    login(client, "val_user")
    r = client.post("/api/valuation/analyze", json={"key": "yahoo:FAKE"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["dcf"]["per_share"] > 0 and out["implied_growth"] is not None
    assert out["assumptions"]["discount_rate"] == 0.09 and len(out["sensitivity"]) == 25
    assert [c["kind"] for c in out["page"]["charts"]] == ["heatmap", "hbar"]
    assert out["page"]["charts"][0]["ref"] == out["price"]
    r2 = client.post("/api/valuation/analyze", json={"key": "yahoo:FAKE", "discount_rate": 0.12, "save": True}).json()
    assert r2["dcf"]["per_share"] < out["dcf"]["per_share"] and r2["record_id"]
    assert client.post("/api/valuation/analyze", json={"key": "fred:GDP"}).status_code == 422
    cmp = client.post("/api/valuation/compare", json={"keys": ["yahoo:FAKE", "yahoo:FAKE2"]}).json()
    assert len(cmp["rows"]) == 2 and cmp["page"]["title"] == "가치평가 비교"
