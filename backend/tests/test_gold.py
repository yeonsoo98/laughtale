"""금 투자 방법별 세후 비교. 손으로 검산한 값과 비교 (규칙은 테스트 안에 고정, yaml 이 바뀌어도 검산식 유지)."""

import pytest

from laughtale.modules.tax.gold import compare, withdrawal_cost

RULES = {
    "gold": {
        "krx": {"verified": "official", "withdraw_vat_rate": 0.1, "withdraw_unit_g": 100},
        "fees": {"verified": False, "krx_trade_fee_rate": 0.003, "krx_fee_vat": False, "krx_fee_vat_rate": 0.1, "krx_storage_rate": 0.0,
                 "withdraw_fee_per_bar": 20000, "etf_expense_ratio": 0.002, "etf_trade_fee_rate": 0.00015},
    },
    "isa": {"verified": "official", "tax_free_general": 2_000_000, "tax_free_low_income": 4_000_000, "separate_tax_rate": 0.099, "min_years": 3},
    "pension": {"verified": "official", "withdrawal_rate_under70": 0.055},
    "dividend": {"verified": "official", "withholding_rate": 0.154},
}


def test_hand_checked_five_years():
    r = {x["key"]: x for x in compare(10_000_000, 5, 0.05, RULES)["rows"]}
    # KRX: 수수료 0.3% 로 사서 9,970,000 x 1.05^5 = 12,724,527, 팔 때 0.3% 수수료 38,174 → 12,686,354, 세금 0
    assert r["krx"]["before_tax"] == 12_724_527 and r["krx"]["tax"] == 0 and r["krx"]["after_tax"] == 12_686_354
    # ETF: 9,998,500 x (1.05 x 0.998)^5 = 12,633,802, 팔 때 1,895 → 이익 2,631,907
    g = r["etf_general"]
    assert g["before_tax"] == 12_633_802 and g["tax"] == round(2_631_907 * 0.154)  # 405,314
    assert r["etf_isa"]["tax"] == round((2_631_907 - 2_000_000) * 0.099)  # 62,559
    assert r["etf_pension"]["tax"] == round(2_631_907 * 0.055)  # 144,755
    assert r["krx"]["gap"] == 0 and g["gap"] == g["after_tax"] - r["krx"]["after_tax"]


def test_isa_low_income_and_loss():
    r = {x["key"]: x for x in compare(10_000_000, 5, 0.05, RULES, isa_low_income=True)["rows"]}
    assert r["etf_isa"]["tax"] == 0  # 이익 263만원 < 서민형 400만원
    loss = {x["key"]: x for x in compare(10_000_000, 3, -0.05, RULES)["rows"]}
    assert all(x["tax"] == 0 for x in loss.values())  # 손실이면 세금 없음


def test_withdrawal_vat_and_bars():
    w = withdrawal_cost(15_000_000, RULES["gold"]["krx"], RULES["gold"]["fees"], price_per_g=140_000)
    assert w["vat"] == 1_500_000 and w["bars"] == 1 and w["fee"] == 20_000  # 107g → 100g 1개
    assert w["checked"] and not w["fee_checked"]


def test_withdrawal_vat_on_cost_not_market_price():
    # 시행령 121조의7 9항: 부가세 과세표준은 산 값(평균단가 x 수량). 금값이 올라도 산 값 기준
    out = compare(10_000_000, 5, 0.05, RULES)
    assert out["withdraw"]["vat"] == round(9_970_000 * 0.1)  # 수수료 0.3% 빼고 산 값의 10%


def test_fee_vat_and_storage():
    rules = {**RULES, "gold": {**RULES["gold"], "fees": {**RULES["gold"]["fees"], "krx_trade_fee_rate": 0.0015, "krx_fee_vat": True,
                                                          "krx_storage_rate": 0.00073}}}
    k = compare(10_000_000, 1, 0.0, rules)["rows"][0]
    # 수수료 0.15% x 1.1 = 0.165%: 산 값 9,983,500. 보관료 9,983,500 x 0.073% x 1.1 = 8,017, 팔 때 16,473
    assert k["fees"] == round(16_500 + 9_983_500 * 0.00073 * 1.1 + 9_983_500 * 0.00165)
    assert k["after_tax"] == round(9_983_500 - 9_983_500 * 0.00073 * 1.1 - 9_983_500 * 0.00165)


def test_short_isa_warns_and_bad_input():
    rows = {x["key"]: x for x in compare(1_000_000, 2, 0.05, RULES)["rows"]}
    assert "3년" in rows["etf_isa"]["note"]
    with pytest.raises(ValueError):
        compare(0, 5, 0.05, RULES)


def test_api_public(client):
    r = client.post("/api/public/gold/compare", json={"amount": 10_000_000, "years": 5, "annual_return": 0.05})
    assert r.status_code == 200 and len(r.json()["rows"]) == 4
    assert client.post("/api/public/gold/compare", json={"amount": 10, "years": 5}).status_code == 422
