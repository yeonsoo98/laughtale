"""금에 투자한다면 어디서 사는 게 세금이 적은가: KRX 금현물, 일반 계좌 금 ETF, ISA 금 ETF, 연금저축 금 ETF.

순수 계산 (DB, 네트워크 없음). 세율은 rules/<연도>.yaml 의 gold.krx, isa, pension, dividend, 수수료는 gold.fees.
가정: 처음에 한 번 사서 기간 끝에 한 번 판다. 금 ETF 는 KRX 금 현물을 담아 가격이 같이 움직인다고 보고,
보수만큼 매년 덜 오른다. 금 ETF 매매차익은 실제 이익과 과세표준 기준가 상승분 중 작은 것에 과세되는데, 둘이 같다고 가정.
"""

from dataclasses import asdict, dataclass

from laughtale.modules.tax.engine import is_verified


@dataclass
class Option:
    key: str
    name: str
    before_tax: float  # 기간 끝 평가액 (보수, 보관료 반영, 팔기 전)
    fees: float  # 사고팔 때 수수료와 그 부가세, 보관료 합계
    tax: float  # 매매차익에 붙는 세금
    after_tax: float  # 다 팔고 손에 남는 돈
    note: str
    checked: bool  # 쓰인 세율이 공식 원문으로 확인됐는지 (수수료는 fees_checked 로 따로)


def compare(amount: float, years: int, annual_return: float, rules: dict, *, isa_low_income: bool = False,
            etf_fee: float | None = None, price_per_g: float | None = None) -> dict:
    """amount: 처음 넣는 돈(원), years: 보유 기간(년), annual_return: 금 가격 연 상승률 가정 (0.05 = 5%)."""
    if amount <= 0 or years <= 0:
        raise ValueError("금액과 기간은 0보다 크게")
    g, isa, pen, div = rules["gold"], rules["isa"], rules["pension"], rules["dividend"]
    krx, f = g["krx"], g["fees"]
    growth = (1 + annual_return) ** years
    er = f["etf_expense_ratio"] if etf_fee is None else etf_fee
    vat = 1 + (f["krx_fee_vat_rate"] if f["krx_fee_vat"] else 0)

    # KRX 금현물: 매매 수수료(+부가세), 매년 보관료(+부가세), 매매차익 비과세
    k_fee = f["krx_trade_fee_rate"] * vat
    k_buy = amount * k_fee
    cost = amount - k_buy  # 금을 산 값 (실물 인출 부가세의 과세표준)
    k_value = cost * growth
    k_storage = sum(cost * (1 + annual_return) ** t for t in range(1, years + 1)) * f["krx_storage_rate"] * vat
    k_sell = k_value * k_fee
    krx_opt = Option("krx", "KRX 금현물", k_value - k_storage, k_buy + k_storage + k_sell, 0.0,
                     k_value - k_storage - k_sell, "매매차익 세금 없음, 금융소득에 합산하지 않음", is_verified(krx))

    # 금 ETF 공통: 사고팔 때 수수료, 매년 보수
    e_buy = amount * f["etf_trade_fee_rate"]
    e_value = (amount - e_buy) * ((1 + annual_return) * (1 - er)) ** years
    e_sell = e_value * f["etf_trade_fee_rate"]
    gain = max(0.0, e_value - e_sell - amount)

    def etf_opt(key: str, name: str, tax: float, note: str, checked: bool) -> Option:
        return Option(key, name, e_value, e_buy + e_sell, tax, e_value - e_sell - tax, note, checked)

    free = isa["tax_free_low_income"] if isa_low_income else isa["tax_free_general"]
    general = etf_opt("etf_general", "일반 계좌 금 ETF", gain * div["withholding_rate"],
                      "매매차익이 배당소득으로 15.4%, 이자와 배당 합계 2,000만원 계산에 들어감", is_verified(div))
    isa_note = f"이익 {round(free / 10_000):,}만원까지 세금 없음, 넘는 몫 9.9%" + (", 3년은 유지해야 혜택" if years < isa["min_years"] else "")
    in_isa = etf_opt("etf_isa", "ISA 금 ETF", max(0.0, gain - free) * isa["separate_tax_rate"], isa_note, is_verified(isa))
    pension = etf_opt("etf_pension", "연금저축 금 ETF", gain * pen["withdrawal_rate_under70"],
                      "55세 뒤 연금으로 받을 때 연금소득세 (70세 전 5.5%). 그 전에 꺼내면 16.5%. 넣을 때 받는 세액공제는 따로",
                      is_verified(pen))
    opts = [krx_opt, general, in_isa, pension]
    best = max(o.after_tax for o in opts)
    rows = []
    for o in opts:
        d = asdict(o) | {"gap": round(o.after_tax - best)}
        rows.append({k: round(v) if isinstance(v, float) else v for k, v in d.items()})
    return {"input": {"amount": amount, "years": years, "annual_return": annual_return, "etf_fee": er, "isa_low_income": isa_low_income},
            "rows": rows, "withdraw": withdrawal_cost(cost, krx, f, price_per_g), "checked": all(r["checked"] for r in rows),
            "fees_checked": is_verified(f), "assumptions": g.get("assumptions", []), "sources": g.get("sources", [])}


def withdrawal_cost(cost: float, krx: dict, fees: dict, price_per_g: float | None = None) -> dict:
    """KRX 금을 팔지 않고 실물(골드바)로 꺼낼 때 드는 돈.
    부가세 과세표준은 시세가 아니라 내가 산 평균단가 x 수량 (조특법 시행령 121조의7 9항) = cost.
    price_per_g: 산 때의 1g 가격. 있으면 인출 단위 개수와 인출 수수료도 계산."""
    grams = cost / price_per_g if price_per_g else None
    bars = int(grams // krx["withdraw_unit_g"]) if grams else 0
    vat = cost * krx["withdraw_vat_rate"]
    fee = bars * fees["withdraw_fee_per_bar"]
    return {"vat": round(vat), "fee": round(fee), "total": round(vat + fee), "bars": bars, "unit_g": krx["withdraw_unit_g"],
            "checked": is_verified(krx), "fee_checked": is_verified(fees)}
