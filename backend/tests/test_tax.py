"""절세 계산. 숫자는 손으로 계산한 값과 비교."""

from datetime import date

import pytest

from laughtale.db.models import Account, Asset, Transaction
from laughtale.modules.portfolio.service import build_positions, value_positions
from laughtale.modules.tax.classify import TaxClass, classify
from laughtale.modules.tax.engine import load_rules, pension_tax_credit
from laughtale.modules.tax.report import Profile, build_report, fifo


def A(i, provider, symbol, name, cls, ccy="KRW"):
    return Asset(id=i, provider=provider, symbol=symbol, name=name, asset_class=cls, currency=ccy, market="KR")


def T(i, acc, aid, d, kind, q=0.0, p=0.0, fx=1.0, amount=0.0):
    return Transaction(id=i, account_id=acc, asset_id=aid, trade_date=d, kind=kind, quantity=q, price=p,
                       fx_rate=fx, amount=amount, fee=0.0, tax=0.0)


@pytest.mark.parametrize("asset,expected", [
    (A(1, "yahoo", "SPY", "SPDR S&P 500", "etf", "USD"), TaxClass.FOREIGN_DIRECT),
    (A(2, "krx", "069500", "KODEX 200", "etf"), TaxClass.KR_EQUITY_ETF),
    (A(3, "krx", "360750", "TIGER 미국S&P500", "etf"), TaxClass.KR_OTHER_ETF),
    (A(4, "krx", "411060", "ACE KRX금현물", "gold"), TaxClass.KR_OTHER_ETF),
    (A(5, "krx", "114800", "KODEX 인버스", "etf"), TaxClass.KR_OTHER_ETF),
    (A(6, "krx", "005930", "삼성전자", "equity"), TaxClass.KR_STOCK),
    (A(7, "manual", "manual:금", "금 1kg", "gold"), TaxClass.GOLD_SPOT),
    (A(8, "manual", "manual:예금", "정기예금", "cash"), TaxClass.INTEREST),
    (A(9, "upbit", "KRW-BTC", "비트코인", "crypto"), TaxClass.CRYPTO),
    (A(10, "krx", "148070", "KOSEF 국고채10년", "etf"), TaxClass.KR_OTHER_ETF),
])
def test_classify(asset, expected):
    assert classify(asset) == expected


def test_fifo_krw_cost():
    d = date(2026, 1, 1)
    r = fifo([T(1, 1, 1, d, "buy", 10, 100, 1000), T(2, 1, 1, date(2026, 2, 1), "buy", 10, 200, 1100),
              T(3, 1, 1, date(2026, 3, 1), "sell", 15, 300, 1200)])
    s = r.sales[0]
    assert s.proceeds_krw == pytest.approx(15 * 300 * 1200)
    assert s.cost_krw == pytest.approx(10 * 100 * 1000 + 5 * 200 * 1100)  # 먼저 산 것부터
    assert r.open_cost(1) == pytest.approx((5, 5 * 200 * 1100))


def test_rules_fallback_and_values():
    r = load_rules(2030)
    assert r["meta"] == {"requested": 2030, "file_year": 2027, "fallback": True}
    r26 = load_rules(2026)
    assert r26["crypto"]["taxed_from"] == date(2029, 1, 1)
    assert r26["pension"]["salary_threshold"] == 55_000_000


def test_pension_rate_by_income():
    assert pension_tax_credit(4_000_000, 0, 50_000_000).credit == 660_000
    hi = pension_tax_credit(4_000_000, 0, 80_000_000)
    assert hi.rate == 0.132 and hi.room_left == 5_000_000 and hi.room_pension_savings == 2_000_000
    assert pension_tax_credit(4_000_000, 0, None).rate == 0.132  # 모르면 보수적으로
    assert pension_tax_credit(0, 0, None, comprehensive_income=40_000_000, salary_only=False).rate == 0.165


def _setup():
    gen = Account(id=1, name="토스", account_type="general", meta={})
    isa = Account(id=2, name="ISA", account_type="isa", opened_on=date(2024, 3, 1),
                  meta={"contributions": {"2024": 20_000_000, "2025": 10_000_000}})
    ps = Account(id=3, name="연금저축", account_type="pension_savings", meta={"contributions": {"2026": 4_000_000}})
    assets = {1: A(1, "yahoo", "AAPL", "Apple", "equity", "USD"), 2: A(2, "yahoo", "TSLA", "Tesla", "equity", "USD"),
              3: A(3, "krx", "360750", "TIGER 미국S&P500", "etf"), 4: A(4, "krx", "069500", "KODEX 200", "etf")}
    txs = [
        T(1, 1, 1, date(2025, 6, 1), "buy", 10, 100, 1300),   # AAPL 원가 1,300,000
        T(2, 1, 1, date(2026, 3, 1), "sell", 5, 150, 1400),   # 이익 5*150*1400 - 650,000 = 400,000
        T(3, 1, 2, date(2026, 1, 5), "buy", 4, 250, 1450),    # TSLA 원가 1,450,000 (아직 보유)
        T(4, 1, 1, date(2026, 4, 1), "dividend", amount=10, fx=1400),  # 배당 14,000
        T(5, 1, 3, date(2026, 2, 1), "buy", 100, 20000),      # 일반 계좌의 해외 ETF → ISA 로 제안
        T(6, 2, 4, date(2024, 3, 2), "buy", 300, 35000),      # ISA 안의 국내주식형 → 일반 계좌로 (선택)
    ]
    accounts = {1: gen, 2: isa, 3: ps}
    positions = build_positions(txs)
    prices = {1: 200.0, 2: 300.0, 3: 22000.0, 4: 40000.0}
    fx_now = {1: 1450.0, 2: 1450.0, 3: 1.0, 4: 1.0}
    return txs, accounts, assets, value_positions(positions, prices, fx_now)


def test_report_numbers():
    txs, accounts, assets, holdings = _setup()
    r = build_report(2026, txs, accounts, assets, holdings, Profile(gross_salary=50_000_000), today=date(2026, 12, 15))
    assert r.overseas_net == 400_000 and r.overseas_tax == 0
    items = {i.key: i for i in r.items}
    # 공제 남은 2,100,000 중 미실현 이익: AAPL 5*200*1450 - 650,000 = 800,000, TSLA 4*300*1450 - 1,450,000 = 290,000
    assert items["overseas"].saving == round(1_090_000 * 0.22)
    assert r.financial_income == 14_000
    assert items["pension"].used == 4_000_000 and items["pension"].saving == round(5_000_000 * 0.165)
    isa = r.isa[0]
    assert isa["contribution_cap_now"] == 60_000_000 and isa["contribution_room"] == 30_000_000  # 3년치 이월
    assert isa["maturity"] == "2027-03-01" and isa["variant"] == "low_income"  # 총급여 5천만 이하 → 서민형
    assert isa["profit"] == 300 * 5000 and isa["tax_at_close"] == 0
    assert isa["taxable_profit"] == 0 and items["isa_free_2"].used == 0  # 국내주식형 ETF 이익은 원래 비과세, 한도 사용 안 함
    sugg = {p.asset: p.suggestion for p in r.placements}
    assert sugg["TIGER 미국S&P500"] == "ISA 또는 연금계좌로" and sugg["KODEX 200"] == "일반 계좌로 (선택)"
    assert r.placements[0].priority == 1


def _isa_report(price_stock, price_kr_etf=10_000.0):
    """ISA: 해외 ETF 이익 500만, 국내 주식과 국내주식형 ETF 는 가격으로 손익 조절."""
    acc = {1: Account(id=1, name="ISA", account_type="isa", opened_on=date(2022, 1, 3), meta={"isa_variant": "general"})}
    assets = {1: A(1, "krx", "360750", "TIGER 미국S&P500", "etf"), 2: A(2, "krx", "005930", "삼성전자", "equity"),
              3: A(3, "krx", "069500", "KODEX 200", "etf")}
    d = date(2024, 1, 2)
    txs = [T(1, 1, 1, d, "buy", 1000, 10_000), T(2, 1, 2, d, "buy", 100, 100_000), T(3, 1, 3, d, "buy", 100, 10_000)]
    h = value_positions(build_positions(txs), {1: 15_000.0, 2: price_stock, 3: price_kr_etf}, {1: 1.0, 2: 1.0, 3: 1.0})
    return build_report(2026, txs, acc, assets, h, Profile(), today=date(2026, 12, 15))


def test_isa_domestic_stock_gain_free_and_loss_netted():
    gain = _isa_report(130_000.0).isa[0]  # 주식 +300만은 한도를 쓰지 않음
    assert gain["profit"] == 8_000_000 and gain["taxable_profit"] == 5_000_000
    assert gain["tax_at_close"] == round(3_000_000 * 0.099) and gain["general_tax"] == round(5_000_000 * 0.154)
    loss = _isa_report(90_000.0).isa[0]  # 주식 -100만은 차감
    assert loss["taxable_profit"] == 4_000_000 and loss["tax_at_close"] == round(2_000_000 * 0.099)
    assert _isa_report(100_000.0, 5_000.0).isa[0]["taxable_profit"] == 5_000_000  # 국내주식형 ETF 손실은 차감 안 함
    r = _isa_report(130_000.0)
    assert {i.key: i for i in r.items}["isa_free_1"].saving == 0 and any("의무기간" in n for n in r.notes)


def test_harvest_losses_when_over_deduction():
    txs, accounts, assets, holdings = _setup()
    txs.append(T(9, 1, 1, date(2026, 5, 1), "sell", 5, 600, 1400))  # 이익 5*600*1400 - 650,000 = 3,550,000
    holdings = value_positions(build_positions(txs), {1: 200.0, 2: 200.0, 3: 22000.0, 4: 40000.0},
                               {1: 1450.0, 2: 1450.0, 3: 1.0, 4: 1.0})
    r = build_report(2026, txs, accounts, assets, holdings, Profile(), today=date(2026, 12, 15))
    assert r.overseas_net == 3_950_000
    assert r.overseas_tax == round((3_950_000 - 2_500_000) * 0.22)
    # TSLA 미실현 손실 4*200*1450 - 1,450,000 = -290,000 → 팔면 290,000 x 22% 절감
    assert {i.key: i for i in r.items}["overseas"].saving == round(290_000 * 0.22)


def test_tax_api(client):
    from tests.test_portfolio_api import login

    assert client.get("/api/tax/rules?year=2026").json()["sections"][0]["verified"] in ("official", "secondary")
    login(client, "tax_user")
    r = client.put("/api/tax/profile", json={"year": 2026, "birth_year": 1998, "gross_salary": 48_000_000})
    assert r.status_code == 200
    assert client.get("/api/tax/profile?year=2026").json()["gross_salary"] == 48_000_000
    acc = client.post("/api/accounts", json={"name": "연금", "account_type": "pension_savings",
                                             "meta": {"contributions": {"2026": 3_000_000}}}).json()
    assert acc["meta"]["contributions"] == {"2026": 3_000_000}
    # 이름만 바꿔도 납입 정보 유지
    acc = client.patch(f"/api/accounts/{acc['id']}", json={"name": "연금저축"}).json()
    assert acc["name"] == "연금저축" and acc["meta"]["contributions"] == {"2026": 3_000_000}
    page = client.get("/api/tax/onepage?year=2026").json()
    assert page["title"] == "올해 세금 한 장 요약" and page["table"]["rows"]
    rep = client.get("/api/tax/report?year=2026").json()
    assert {i["key"] for i in rep["items"]} >= {"overseas", "financial", "pension"}
    both = client.get("/api/tax/report?year=2026&page=true").json()
    assert both["page"]["title"] == "올해 세금 한 장 요약" and both["items"]
    assert client.get("/api/tax/report?year=1990").status_code == 422
