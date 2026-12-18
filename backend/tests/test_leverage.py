"""레버리지 매일 복리. 손으로 검산한 값."""

import pytest

from laughtale.modules.macro.leverage import drawdown, load_rules, naive, simulate, zigzag


def test_zigzag_hand_checked():
    z = zigzag(2, 0.10, 2)
    assert z["index"] == pytest.approx(-0.01)  # 1.1 x 0.9 = 0.99
    assert z["leveraged"] == pytest.approx(-0.04)  # 1.2 x 0.8 = 0.96
    assert z["naive"] == pytest.approx(-0.02)
    # 100일 동안 +-3% 반복: 지수 0.9991^50 = -4.4%, 3배는 (1.09 x 0.91)^50 = 0.9919^50 = -33.4%
    z = zigzag(100, 0.03, 3)
    assert z["index"] == pytest.approx(0.9991 ** 50 - 1, abs=1e-6)
    assert z["leveraged"] == pytest.approx(0.9919 ** 50 - 1, abs=1e-6)


def test_simulate_costs_hand_checked():
    assert simulate([0.01], 3, fee=0.0252)[0] == pytest.approx(1.0299)  # 1 + 0.03 - 0.0252/252
    assert simulate([0.01], 2, rates=[0.0504])[0] == pytest.approx(1.0198)  # 빌린 1배분 이자 0.0504/252
    assert simulate([0.05, -0.05], 1) == pytest.approx([1.05, 0.9975])
    assert simulate([-0.40], 3) == [0.0]  # 하루 -120% 는 0 에서 멈춤
    assert naive(0.5, 3) == 1.5


def test_drawdown():
    assert drawdown([1, 1.2, 0.6, 0.9]) == pytest.approx(-0.5)
    assert drawdown([1, 2, 3]) == 0


def test_rules_file_marks_unverified():
    items = load_rules()["items"]
    assert {i["key"] for i in items} >= {"education", "deposit", "single_stock", "pension"}
    assert all(i["source"]["url"].startswith("https://") for i in items)
    assert any(i["verified"] is False for i in items)


def test_leverage_api(client, monkeypatch):
    from datetime import date, timedelta

    import laughtale.api.routers.learn as L
    from laughtale.core.types import Bar
    days = [date(2005, 1, 3) + timedelta(days=i) for i in range(40)]
    closes = [100 * (1.01 if i % 2 else 0.99) ** 1 for i in range(40)]

    def fake(db, prov, sym, start, end=None):
        if prov == "fedboard":
            return [Bar(date=d, open=0, high=0, low=0, close=2.52, volume=0) for d in days]
        v, out = 100.0, []
        for d, c in zip(days, closes, strict=True):
            v *= c / 100
            out.append(Bar(date=d, open=v, high=v, low=v, close=v, volume=0))
        return out
    monkeypatch.setattr(L, "get_bars", fake)
    monkeypatch.setitem(L.LEV_PERIODS, "t", ("2005-01-10", "2005-02-11", "시험"))
    r = client.get("/api/public/leverage/sim?period=t").json()
    s = r["summary"]
    assert r["actual"] is None and s["x3"] < s["index"] * 3  # 오르내림 반복 → 끌림
    assert client.get("/api/public/leverage/sim?period=nope").status_code == 422
    z = client.get("/api/public/leverage/zigzag?days=2&move=0.1&lev=-1").json()
    assert z["leveraged"] == pytest.approx(0.9 * 1.1 - 1)
    assert client.get("/api/public/leverage/rules").json()["items"]
