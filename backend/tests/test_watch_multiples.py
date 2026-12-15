"""멀티플 근거 계산: 과거 PER 범위 (미래 정보 없이 그 시점 4분기), EV/EBITDA, PEG, 시나리오, 판단 채점."""

from datetime import date, timedelta

from laughtale.modules.watch.multiples import (
    ev_band,
    ev_fair,
    ev_now,
    monthly,
    peg,
    per_band,
    quantile,
    scenarios,
)
from laughtale.modules.watch.notes import build, grade

from .test_portfolio_api import login


def _closes(start: date, days: int, f):
    return [(start + timedelta(days=i), f(i)) for i in range(days)]


def test_per_band_uses_ttm_known_at_the_time():
    # 분기 EPS 1 씩 → 4분기 합 4. 2021-01-01 부터 2 씩 → 합이 점점 8 로
    eps = [(f"20{y}-{m:02d}-15", 1.0) for y in (19, 20) for m in (1, 4, 7, 10)] + [(f"2021-{m:02d}-15", 2.0) for m in (1, 4, 7, 10)]
    closes = _closes(date(2020, 1, 1), 800, lambda i: 80.0)
    b = per_band(eps, closes, "USD")
    pts = dict(b["points"])
    assert pts["2020-06-30"] == 20.0  # 2020 년엔 합 4 → PER 20
    assert pts["2021-02-28"] == 16.0  # 1월 발표 뒤 합 5
    assert pts["2021-12-31"] == 10.0  # 합 8
    assert b["min"] == 10.0 and b["max"] == 20.0 and b["low"] <= b["mid"] <= b["high"]


def test_per_band_skips_losses_and_tiny_eps():
    eps = [(f"2020-{m:02d}-01", v) for m, v in ((1, -1.0), (4, -1.0), (7, 0.05), (10, 0.05), (12, 0.05))]
    b = per_band(eps, _closes(date(2020, 10, 1), 120, lambda i: 10.0), "USD")
    assert b["n"] == 0 and b["skipped"] > 0
    b = per_band(eps, _closes(date(2020, 10, 1), 120, lambda i: 10.0), "KRW")  # 원화는 반올림 문제 없음, 적자만 제외
    assert b["n"] == 0


def test_ev_now_and_fair():
    data = {"shares": 100.0, "debt": ["2026-09-30", 300.0], "cash": ["2026-09-30", 100.0],
            "ebitda_q": [("q4", 25.0), ("q3", 25.0), ("q2", 25.0), ("q1", 25.0)], "currency": "USD", "financial_currency": "USD"}
    e = ev_now(data, 10.0)
    assert e["market_cap"] == 1000.0 and e["ev"] == 1200.0 and e["ebitda"] == 100.0 and e["multiple"] == 12.0
    assert ev_fair(12.0, 100.0, e["net_debt"], 100.0) == 10.0  # 지금 배수면 지금 가격
    assert ev_fair(15.0, 100.0, 200.0, 100.0) == 13.0
    assert "ADR" in ev_now({**data, "financial_currency": "TWD"}, 10.0)["issue"]
    assert ev_now({**data, "ebitda_q": data["ebitda_q"][:2]}, 10.0).get("multiple") is None


def test_ev_band_annual():
    hist = {"ebitda_a": [("2024-12-31", 100.0), ("2025-12-31", 200.0)], "shares_a": [("2024-12-31", 10.0), ("2025-12-31", 10.0)],
            "debt_a": [("2024-12-31", 50.0)], "cash_a": [("2025-12-31", 100.0)]}
    closes = _closes(date(2024, 12, 1), 500, lambda i: 100.0)
    b = ev_band(hist, closes)
    assert b["points"] == [("2024-12-31", 10.5), ("2025-12-31", 4.5)]


def test_peg_and_scenarios():
    p = peg(30.0, 0.15)
    assert p["per_at_1"] == 15.0 and p["peg"] == 2.0 and not p["issue"]
    assert peg(30.0, -0.1)["peg"] is None and peg(30.0, 0.8)["issue"]
    band = {"n": 10, "low": 18.04, "mid": 25.0, "high": 31.96}
    assert scenarios(band, 40.0, None) == {"bear": 18.0, "base": 25.0, "bull": 32.0, "from": "band"}
    assert scenarios({"n": 1}, 20.0, None)["bear"] == 16.0
    assert scenarios(band, 40.0, {"bear": 1, "base": 2, "bull": 3})["from"] == "saved"
    assert quantile([1, 2, 3, 4, 5], 0.5) == 3 and len(monthly(_closes(date(2024, 1, 1), 70, lambda i: i))) == 3


def test_grade_and_page():
    d0 = date(2026, 1, 2)
    closes = _closes(d0, 30, lambda i: 100.0 + i)
    g = grade({"price_at": 100.0, "fair": 110.0, "created": d0}, closes)
    assert g["reached"] == "2026-01-12" and g["view"] == "싸다" and round(g["ret"], 1) == 29.0
    g2 = grade({"price_at": 100.0, "fair": 90.0, "created": d0}, closes)
    assert g2["reached"] is None and g2["view"] == "비싸다"
    page = build([{**g, "date": "2026-01-02", "name": "A", "method_ko": "PER", "multiple": 20, "memo": "", "reached_txt": "x"}])
    assert page.figures[0].value == 1 and page.figures[1].value == 1


def test_scenarios_and_notes_api(client, monkeypatch):
    from laughtale.data import registry

    for p in registry.list_providers():
        monkeypatch.setattr(p, "search", lambda q: [])
    login(client, "mult_user")
    client.post("/api/watch/items", json={"group": "G", "provider": "manual", "symbol": "manual:X", "name": "X", "asset_class": "other", "currency": "USD"})
    iid = client.get("/api/watch/groups").json() and client.get("/api/watch/board", params={"group": "G"}).json()["rows"][0]["id"]
    assert client.get(f"/api/watch/items/{iid}/analysis").status_code == 400  # 비상장
    assert client.put(f"/api/watch/items/{iid}/scenarios", json={"method": "per", "bear": 10, "base": 20, "bull": 30}).status_code == 200
    row = client.get("/api/watch/board", params={"group": "G"}).json()["rows"][0]
    assert row["target_per"] == 20
    assert client.put(f"/api/watch/items/{iid}/scenarios", json={"method": "per"}).status_code == 200
    assert client.get("/api/watch/board", params={"group": "G"}).json()["rows"][0]["target_per"] is None
    assert client.put(f"/api/watch/items/{iid}/scenarios", json={"method": "bad"}).status_code == 422
    n = client.post("/api/watch/notes", json={"item_id": iid, "method": "per", "multiple": 20, "price_at": 10, "fair": 12, "memo": "이유"})
    assert n.status_code == 201 and n.json()["memo"] == "이유"
    page = client.get("/api/watch/notes/onepage").json()
    assert len(page["rows"]) == 1 and page["page"]["title"] == "내 멀티플 판단 기록"
    assert client.delete(f"/api/watch/notes/{n.json()['id']}").status_code == 204
