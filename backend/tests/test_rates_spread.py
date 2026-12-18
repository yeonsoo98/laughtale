from datetime import date, timedelta

from laughtale.modules.macro.rates import inversions, months_to_recession, spread


def test_spread_hand_checked():
    d1, d2, d3 = date(2026, 1, 2), date(2026, 1, 5), date(2026, 1, 6)
    s = spread({d1: 4.50, d2: 4.40, d3: 4.30}, {d1: 4.00, d2: 4.60})
    assert [(d, round(v, 2)) for d, v in s] == [(d1, 0.50), (d2, -0.20)]  # d3 은 단기 값 없음


def test_inversions_need_min_days():
    start = date(2022, 7, 1)
    pts = [(start + timedelta(days=i), -0.1 if 10 <= i < 40 else 0.2) for i in range(60)]
    pts[5] = (pts[5][0], -0.05)  # 하루 역전은 제외
    inv = inversions(pts, min_days=20)
    assert len(inv) == 1 and inv[0]["days"] == 30 and inv[0]["start"] == start + timedelta(days=10)
    assert inv[0]["low"] == -0.1


def test_months_to_recession():
    assert months_to_recession(date(2006, 6, 1)) == 18  # 2006-06 → 2007-12
    assert months_to_recession(date(2019, 8, 1)) == 6  # 2019-08 → 2020-02
    assert months_to_recession(date(2022, 7, 1)) is None
    assert months_to_recession(date(1982, 1, 20)) == 0  # 1981-07 ~ 1982-11 침체 중에 시작


def test_spread_api(client, monkeypatch):
    import laughtale.api.routers.learn as L
    from laughtale.core.types import Bar
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(60)]

    def fake(db, prov, sym, start, end=None):
        v = (lambda i: 4.0) if sym == "UST10Y" else (lambda i: 4.3 if i < 30 else 3.9)  # 처음 30일 역전
        return [Bar(date=d, open=0, high=0, low=0, close=v(i), volume=0) for i, d in enumerate(days)]
    monkeypatch.setattr(L, "get_bars", fake)
    r = client.get("/api/public/rates/spread?years=2").json()
    assert round(r["last"]["value"], 2) == 0.10 and r["last"]["long"] == 4.0
    assert len(r["inversions"]) == 1 and r["inversions"][0]["days"] == 30 and r["inversions"][0]["months_to_recession"] is None
    assert r["recessions_checked"] is False and r["recessions"][-1]["from"] == "2020-02-01"
