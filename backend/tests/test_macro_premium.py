from datetime import date

import pytest

from laughtale.modules.macro.premium import TROY_OUNCE_G, premium, series, summary


def test_coin_premium_hand_checked():
    # 업비트 1억 4,000만원, Coinbase 100,000달러, 환율 1,350원 → 1억 3,500만원보다 3.7037% 비쌈
    assert premium(140_000_000, 100_000, 1_350) == pytest.approx(140 / 135 - 1)
    assert premium(135_000_000, 100_000, 1_350) == pytest.approx(0.0)


def test_gold_premium_units():
    # 온스당 3,700달러, 환율 1,350원 → 1g 160,593원. KRX 165,000원이면 약 2.74% 비쌈
    per_g = 3_700 / TROY_OUNCE_G * 1_350
    assert per_g == pytest.approx(160_592.9, abs=0.1)
    assert premium(165_000, 3_700, 1_350, TROY_OUNCE_G) == pytest.approx(165_000 / per_g - 1)


def test_series_aligns_dates_and_fx_shift():
    d1, d2, d3 = date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16)
    krw, usd = {d1: 135.0, d2: 140.0, d3: 150.0}, {d1: 0.1, d2: 0.1}  # d3 해외값 없음 → 빠짐
    fx = {d2: 1350.0, d3: 1400.0}
    rows = series(krw, usd, fx, fx_shift=1)  # d1 → d2 환율, d2 → d3 환율
    assert [r["date"] for r in rows] == ["2026-12-14", "2026-12-15"]
    assert rows[0]["premium"] == pytest.approx(0.0) and rows[1]["premium"] == pytest.approx(140 / 140 - 1)
    # 환율이 주말로 비면 직전 3일 안의 값
    assert series({d3: 135.0}, {d3: 0.1}, {d1: 1350.0})[0]["fx"] == 1350.0
    assert series({d3: 135.0}, {d3: 0.1}, {date(2026, 12, 1): 1350.0}) == []
    s = summary(rows)
    assert s["days"] == 2 and s["max"] == pytest.approx(0.0)


def test_bad_inputs():
    with pytest.raises(ValueError):
        premium(0, 1, 1)
    assert summary([]) is None
