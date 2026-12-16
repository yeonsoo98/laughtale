"""적립: 계획(환급, 한도), 매달 모았다면, 실천 현황, 쉬운 적정주가. 손으로 계산한 값으로 확인."""

from datetime import date
from itertools import pairwise

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from laughtale.api.main import app
from laughtale.api.routers import saving
from laughtale.modules.saving.dca import simulate, yearly_rate
from laughtale.modules.saving.plan import Plan, board, build
from laughtale.modules.saving.progress import progress
from laughtale.modules.tax.engine import estimate_tax, load_rules
from laughtale.modules.watch.easy import judge


def test_estimate_tax_by_hand():
    r = load_rules(2026)
    # 3,600만: 공제 1,065만, 국민연금 171만, 본인 150만 → 과세표준 2,214만 → 산출 206.1만, 세액공제 한도 71.6만, 표준 13만
    assert estimate_tax(36_000_000, r) == pytest.approx(2_061_000 - 716_000 - 130_000, abs=1)
    assert estimate_tax(0, r) == 0
    got = [estimate_tax(s * 1e6, r) for s in range(10, 300, 5)]
    assert got == sorted(got)  # 구간 경계에서 거꾸로 가지 않음


def test_plan_refund_is_capped_by_tax():
    low = build(Plan(salary=28_000_000, pension_savings=500_000), 2026)
    assert low["credit"] == 990_000 and low["capped"] and low["refund"] == low["tax"] < 500_000
    assert low["useful_monthly"] == pytest.approx(low["tax"] / 0.165 / 12, abs=1)
    ok = build(Plan(salary=50_000_000, pension_savings=500_000, irp=250_000, isa=300_000), 2026)
    assert ok["refund"] == 1_485_000 and not ok["capped"] and ok["locked"] == 750_000 and ok["monthly"] == 1_050_000
    assert build(Plan(salary=60_000_000, pension_savings=500_000), 2026)["refund"] == 792_000
    # 결정세액을 직접 넣으면 그 값 (지방세 10% 더함)
    assert build(Plan(salary=50_000_000, decided_tax=100_000, pension_savings=500_000), 2026)["refund"] == 110_000
    over = build(Plan(salary=50_000_000, pension_savings=800_000, isa=2_000_000), 2026)["notes"]
    assert any("월 50만원까지만" in n["text"] for n in over) and any("ISA는" in n["text"] for n in over)


def test_dca_by_hand():
    idx = pd.to_datetime(["2024-01-02", "2024-01-31", "2024-02-01", "2024-03-04", "2024-03-29"])
    p = pd.DataFrame({"a": [100, 50, 50, 100, 200], "b": [10, 10, 10, 10, 10]}, index=idx, dtype=float)
    r = simulate(p, {"a": 50, "b": 50}, 200, pd.Timestamp("2024-01-01"))
    # 1월 반반(a 1주, b 10주) → 2월 a 125, b 75 (a 가 반값이라 더 삼) → 3월 a 12.5, b 187.5 → a 3.625주 x 200 + b 36.25주 x 10
    assert (r["months"], r["paid"], r["value"]) == (3, 600, 1087.5)
    assert [a["paid"] for a in r["assets"]] == [237.5, 362.5]
    assert r["worst"] == pytest.approx(-0.25) and r["worst_on"] == "2024-01-31"  # (50 + 100) / 200
    assert r["series"][-1] == {"date": "2024-03-29", "paid": 600, "value": 1088}
    late = simulate(p.assign(b=[None, None, 10, 10, 10]), {"a": 1, "b": 1}, 200, pd.Timestamp("2024-01-01"))
    assert late["from"] == "2024-02-01" and late["late"] and late["months"] == 2
    with pytest.raises(ValueError):
        simulate(p, {"a": 0}, 200, idx[0])


def test_yearly_rate():
    m = 1.1 ** (1 / 12)
    assert yearly_rate([100] * 24, sum(100 * m ** (24 - i) for i in range(24))) == pytest.approx(0.1, abs=1e-6)
    assert yearly_rate([100] * 5, 500) is None


def test_progress():
    rows = [(date(2026, 10, 5), "isa", 100.0), (date(2026, 11, 5), "overseas", 50.0), (date(2026, 12, 1), "irp", 30.0), (date(2026, 12, 2), "isa", 20.0)]
    r = progress(rows, {"isa": 100, "irp": 30}, date(2026, 12, 16))
    assert (r["goal"], r["done"], r["streak"]) == (130, 50, 3)
    assert {b["key"]: b["done"] for b in r["buckets"]} == {"pension_savings": 0, "isa": 20, "irp": 30, "general": 0}
    assert progress(rows[:2], None, date(2026, 12, 16))["streak"] == 2  # 이번 달은 아직 안 사도 유지
    assert progress([], None, date(2026, 12, 16))["streak"] == 0


def test_easy_judge():
    band = {"n": 60, "low": 10.0, "mid": 15.0, "high": 20.0}
    assert [judge(p, 10, 12, band)["verdict"] for p in (90, 100, 200, 201)] == ["low", "fair", "fair", "high"]
    r = judge(150, 10, 12, band)
    assert (r["low"], r["mid"], r["high"], r["next"]) == (100, 150, 200, 180)
    for args in ((100, None, None, {}), (100, -1, 2, band), (100, 10, 12, {"n": 5})):
        assert judge(*args)["verdict"] is None and judge(*args)["why"]


def test_saving_api(client, monkeypatch):
    saving._HITS.clear()
    saving._CACHE.clear()
    calls = []
    idx = pd.bdate_range("2020-01-01", "2024-12-31")

    def fake(db, keys, start, end, base):
        calls.append(keys)
        return pd.DataFrame({k: range(100, 100 + len(idx)) for k in keys}, index=idx, dtype=float), []

    monkeypatch.setattr(saving, "load_panel", fake)
    anon = TestClient(app)
    body = {"weights": {"yahoo:SPY": 80, "yahoo:GLD": 20, "yahoo:QQQ": 0}, "monthly": 500_000, "start": "2020-01-01"}
    r = anon.post("/api/public/saving", json=body).json()
    assert r["months"] == 60 and r["paid"] == 30_000_000 and [a["name"] for a in r["assets"]] == ["미국 대표기업 500", "금"]
    anon.post("/api/public/saving", json=body)
    assert len(calls) == 1  # 같은 조건은 다시 계산하지 않음
    for bad in ({"weights": {"yahoo:XYZ": 1}}, {"weights": {"yahoo:SPY": 0}}, {"start": date.today().isoformat()}, {"start": "1999-01-01"}, {"monthly": 1}):
        assert anon.post("/api/public/saving", json={**body, **bad}).status_code == 422, bad
    codes = [anon.post("/api/public/saving", json={**body, "monthly": 20_000 + i}).status_code for i in range(saving.MAX_HITS)]
    assert codes[0] == 200 and codes[-1] == 429


def test_plan_api(client):
    anon = TestClient(app)
    assert anon.post("/api/public/plan", json={"salary": 50_000_000, "pension_savings": 500_000}).json()["refund"] == 990_000
    assert anon.get("/api/public/numbers").json()["pension_limit"] == 6_000_000
    assert anon.get("/api/plan").status_code == 401
    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    assert client.put("/api/plan", json={"salary": 1}).status_code == 422
    r = client.put("/api/plan", json={"salary": 40_000_000, "pension_savings": 500_000, "isa": 300_000}).json()
    assert r["plan"]["isa"] == 300_000 and r["progress"]["goal"] == 800_000 and r["salary"] == 40_000_000
    assert client.get("/api/tax/profile").json()["gross_salary"] == 40_000_000


def test_tax_report_does_not_promise_more_than_tax():
    from laughtale.modules.tax.report import Profile, build_report

    def saving_of(**kw):
        r = build_report(2026, [], {}, {}, [], Profile(**kw), date(2026, 12, 16))
        return next(i for i in r.items if i.key == "pension").saving

    assert saving_of(gross_salary=60_000_000) == 1_188_000
    assert 300_000 < saving_of(gross_salary=28_000_000) < 500_000  # 한도는 148.5만, 낼 세금이 적음
    assert saving_of(gross_salary=28_000_000, decided_tax=0) == 0


def test_this_year_refund_counts_only_remaining_months():
    p = Plan(salary=48_000_000, pension_savings=300_000)
    new = build(p, 2026, month=12)
    assert (new["refund"], new["refund_year"], new["refund_now"], new["months_left"]) == (594_000, 49_500, 0, 1)
    # 11달 동안 330만원, 이번 달 몫은 이미 넣음
    old = build(p, 2026, month=12, paid=(3_300_000, 0), paid_now=(300_000, 0))
    assert (old["refund_now"], old["refund_year"], old["paid_year"]) == (544_500, 544_500, 3_300_000)


def test_board_matches_law():
    b = board(2026)
    edges = [(x["lo"], x["hi"]) for x in b["bands"]]
    assert edges[0][0] == 0 and edges[-1][1] is None and all(a[1] == c[0] for a, c in pairwise(edges))
    rate = {x["hi"]: x["rate"] for x in b["bands"]}
    free = {x["hi"]: x["isa_free"] for x in b["bands"]}
    assert (rate[55_000_000], rate[70_000_000]) == (0.165, 0.132)
    assert (free[50_000_000], free[55_000_000], free[None]) == (4_000_000, 2_000_000, 2_000_000)
    for x in b["bands"]:
        assert x["refund"] <= x["tax"] and (x["hi"] is None or x["lo"] < x["salary"] <= x["hi"])
    assert b["bands"][3]["refund"] == 1_485_000 and b["bands"][-1]["refund"] == 1_188_000
    assert TestClient(app).get("/api/public/accounts").json()["pension"]["combined_limit"] == 9_000_000


def test_plan_and_tax_use_same_pension_payment(client):
    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    acc = client.post("/api/accounts", json={"name": "연금 확인용", "broker": "toss", "account_type": "pension_savings"}).json()
    try:
        asset = client.post("/api/assets", json={"provider": "manual", "symbol": "manual:연금펀드", "name": "연금펀드", "asset_class": "fund", "currency": "KRW"}).json()
        today = date.today()
        client.post("/api/transactions", json={"account_id": acc["id"], "asset_id": asset["id"], "trade_date": f"{today.year}-01-01", "kind": "buy", "quantity": 1, "price": 1_000_000}).raise_for_status()
        r = client.put("/api/plan", json={"salary": 48_000_000, "pension_savings": 100_000}).json()["result"]
        item = next(i for i in client.get("/api/tax/report").json()["items"] if i["key"] == "pension")
        assert r["paid_year"] == item["used"] == 1_000_000 and r["refund_now"] == 165_000
    finally:
        client.delete(f"/api/accounts/{acc['id']}")


def test_free_plan_locks_only_tracking(client, monkeypatch):
    from laughtale.billing import plans

    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    client.put("/api/plan", json={"salary": 48_000_000, "pension_savings": 100_000}).raise_for_status()
    assert client.get("/api/plan").json()["locked"] is False
    monkeypatch.setattr(plans.get_settings(), "enforce_plans", True)
    r = client.get("/api/plan").json()
    assert r["locked"] and r["plan"]["pension_savings"] == 100_000 and r["result"]["refund"] == 198_000
    assert r["progress"]["done"] == 0 and r["result"]["refund_now"] == 0
    assert client.put("/api/plan/deposits", json={"month": date.today().strftime("%Y-%m"), "amounts": {"isa": 1}}).status_code == 402


def test_deposit_marks(client):
    """거래 없이 '넣었음' 만으로 이번 달, 올해 환급, 절세 화면이 함께 바뀜. 같은 달 매수와 두 번 세지 않음."""
    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    client.put("/api/plan", json={"salary": 48_000_000, "pension_savings": 100_000, "isa": 200_000}).raise_for_status()
    today = date.today()
    month = today.strftime("%Y-%m")

    def put(**kw):
        return client.put("/api/plan/deposits", json={"month": month, "amounts": kw})

    def used():
        return next(i for i in client.get("/api/tax/report").json()["items"] if i["key"] == "pension")["used"]

    r = put(pension_savings=100_000, isa=200_000).json()
    assert r["progress"]["done"] == 300_000 and r["result"]["paid_year"] == 100_000 == used() and r["result"]["refund_now"] == 16_500
    assert put(pension_savings=100_000).json()["progress"]["done"] == 300_000  # 다시 눌러도 늘지 않음
    acc = client.post("/api/accounts", json={"name": "표시 확인용", "broker": "toss", "account_type": "pension_savings"}).json()
    try:
        asset = client.post("/api/assets", json={"provider": "manual", "symbol": "manual:표시펀드", "name": "표시펀드", "asset_class": "fund", "currency": "KRW"}).json()
        client.post("/api/transactions", json={"account_id": acc["id"], "asset_id": asset["id"], "trade_date": today.isoformat(), "kind": "buy", "quantity": 1, "price": 90_000}).raise_for_status()
        r = client.get("/api/plan").json()
        assert r["result"]["paid_year"] == 100_000 == used() and r["progress"]["done"] == 300_000
    finally:
        client.delete(f"/api/accounts/{acc['id']}")
    assert put(pension_savings=0, isa=0).json()["progress"]["done"] == 0
    assert put(stock=1).status_code == 422 and put(isa=-1).status_code == 422
    for bad in (f"{today.year + 1}-01", f"{today.year - 2}-12", "2026-13"):
        assert client.put("/api/plan/deposits", json={"month": bad, "amounts": {"isa": 1}}).status_code == 422
    assert TestClient(app).put("/api/plan/deposits", json={"month": month, "amounts": {"isa": 1}}).status_code == 401


def test_progress_past_month_and_streak():
    s = progress([(date(2026, 10, 5), "isa", 100_000.0)], {"isa": 100_000}, date(2026, 12, 16), {("2026-11", "isa"): 100_000.0, ("2026-10", "isa"): 80_000.0})
    assert s["streak"] == 2 and [h["amount"] for h in s["history"][-3:]] == [100_000, 100_000, 0]
