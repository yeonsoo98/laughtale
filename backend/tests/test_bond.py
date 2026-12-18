"""채권 가격, 듀레이션. 손으로 검산한 값 (교과서 예제와 같은 방식)."""

import pytest

from laughtale.modules.macro.bond import approx_change, durations, holding_return, price


def test_par_bond_price_is_100():
    # 표면금리와 수익률이 같으면 액면가
    assert price(0.03, 0.03, 10) == pytest.approx(100)
    assert price(0.05, 0.05, 3, freq=1) == pytest.approx(100)


def test_hand_checked_price():
    # 연 1회 이자 5%, 3년, 수익률 6%: 5/1.06 + 5/1.06^2 + 105/1.06^3 = 4.7170 + 4.4500 + 88.1600 = 97.3270
    assert price(0.05, 0.06, 3, freq=1) == pytest.approx(97.3270, abs=1e-4)
    # 무이표 10년, 수익률 4%, 연 1회: 100 / 1.04^10 = 67.5564
    assert price(0.0, 0.04, 10, freq=1) == pytest.approx(67.5564, abs=1e-4)


def test_duration_hand_checked():
    # 위 3년 채권: 맥컬리 = (1x4.7170 + 2x4.4500 + 3x88.1600) / 97.3270 = 2.8574년, 수정 = 2.8574 / 1.06 = 2.6957
    d = durations(0.05, 0.06, 3, freq=1)
    assert d["macaulay"] == pytest.approx(2.8574, abs=1e-4)
    assert d["modified"] == pytest.approx(2.6957, abs=1e-4)
    # 무이표채의 맥컬리 듀레이션은 만기와 같음
    assert durations(0.0, 0.04, 10, freq=1)["macaulay"] == pytest.approx(10)


def test_approx_matches_exact_for_small_moves():
    d = durations(0.03, 0.03, 10)
    exact = price(0.03, 0.04, 10) / price(0.03, 0.03, 10) - 1
    assert approx_change(d["modified"], 0.01, d["convexity"]) == pytest.approx(exact, abs=5e-4)
    assert approx_change(d["modified"], 0.01) < exact  # 볼록성을 빼면 하락을 조금 과장
    # 금리 1%p 오르면 10년물 약 -8.2%, 1%p 내리면 약 +9.0% (오를 때 덜 잃고 내릴 때 더 버는 볼록성)
    assert approx_change(d["modified"], 0.01, d["convexity"]) == pytest.approx(-0.0819, abs=2e-3)
    assert approx_change(d["modified"], -0.01, d["convexity"]) == pytest.approx(0.0898, abs=2e-3)


def test_holding_return_and_bad_input():
    assert holding_return(0.04, 7.0, 0.0) == pytest.approx(0.04)
    assert holding_return(0.04, 7.0, 0.01) == pytest.approx(-0.03)
    with pytest.raises(ValueError):
        price(0.03, 0.03, 0)


def test_irp_mix_hand_checked():
    from laughtale.core.types import AssetClass as A
    from laughtale.modules.tax.irp import Item, kind_of, mix
    rules = {"irp_assets": {"risky_limit": 0.70}}
    items = [Item("TIGER 미국S&P500", A.EQUITY, "KRW", 700), Item("KODEX 국고채3년", A.BOND, "KRW", 200),
             Item("ACE 미국30년국채액티브", A.BOND, "KRW", 50), Item("예금", A.CASH, "KRW", 50)]
    m = mix(items, rules)
    assert m["risky_min"] == pytest.approx(0.70) and m["risky_max"] == pytest.approx(0.75)
    assert m["status"] == "maybe_over" and m["room"] == 0
    assert kind_of(Item("ACE 미국30년국채액티브(H)", A.BOND, "KRW", 1)) == "likely_safe"
    assert kind_of(Item("KODEX 레버리지", A.EQUITY, "KRW", 1)) == "not_allowed"
    ok = mix([Item("TIGER 미국S&P500", A.EQUITY, "KRW", 600), Item("예금", A.CASH, "KRW", 400)], rules)
    assert ok["status"] == "ok" and ok["room"] == 100  # 1,000 x 70% - 600
    assert mix([], rules)["status"] == "empty"


def test_bond_api(client, monkeypatch):
    r = client.get("/api/public/bond/calc?coupon=0.05&ytm=0.06&years=3&dy=0").json()
    assert r["price"] == pytest.approx(price(0.05, 0.06, 3))
    by = {b["years"]: b["change"] for b in client.get("/api/public/bond/calc?dy=0.01").json()["by_years"]}
    assert by[1] > by[10] > by[30]  # 만기가 길수록 더 크게 내림
    assert client.get("/api/public/bond/calc?years=100").status_code == 422

    from datetime import date

    import laughtale.api.routers.learn as L
    from laughtale.core.types import Bar
    monkeypatch.setattr(L, "get_bars", lambda db, prov, sym, start, end=None: [
        Bar(date=date(2026, 12, d), open=4.0, high=4.0, low=4.0, close=4.0 + d / 100, volume=0) for d in range(1, 18)])
    out = client.get("/api/public/rates?keys=UST2Y,KTB10Y&years=1").json()
    assert [s["key"] for s in out["series"]] == ["UST2Y"] and out["series"][0]["asof"] == "2026-12-17"
    assert out["unavailable"][0]["key"] == "KTB10Y" and "ECOS" in out["unavailable"][0]["why"]  # 테스트에는 키 없음
    assert len(client.get("/api/public/rates?keys=UST10Y&years=10").json()["series"][0]["points"]) == 4  # 주 1회(3주) + 마지막 날
    assert client.get("/api/public/rates?keys=NOPE").status_code == 422


def test_irp_mix_api_empty(client):
    client.post("/api/auth/login", json={"username": "tester", "password": "password123"})
    r = client.get("/api/macro/irp-mix").json()
    assert r["status"] == "empty" and r["limit"] == 0.70 and r["checked"] is True
