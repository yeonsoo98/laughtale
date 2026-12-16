"""연간 절세 점검. 거래 원장, 계좌, 보유 평가, 개인 정보 → 항목별 사용, 한도, 여유, 할 일.

모두 순수 함수 (DB, 네트워크 없음). 세율과 한도는 rules (load_rules) 에서.
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date

from laughtale.core.types import AccountType
from laughtale.db.models import Account, Asset, Transaction
from laughtale.modules.portfolio.service import Holding
from laughtale.modules.tax.classify import GENERAL_ACCOUNT_TAX, LABEL, TaxClass, classify
from laughtale.modules.tax.engine import estimate_tax, load_rules, pension_rate, pension_tax_credit

TAX_ADVANTAGED = {AccountType.ISA, AccountType.IRP, AccountType.PENSION_SAVINGS}
PENSION = {AccountType.IRP, AccountType.PENSION_SAVINGS}


@dataclass
class Profile:
    birth_year: int | None = None
    gross_salary: float | None = None
    comprehensive_income: float | None = None
    salary_only: bool = True
    decided_tax: float | None = None  # 결정세액 (적립 계획에서 입력, 지방세 제외)


# ---------- 선입선출 양도차익 ----------
@dataclass
class Sale:
    trade_date: date
    asset_id: int
    quantity: float
    proceeds_krw: float
    cost_krw: float

    @property
    def gain_krw(self) -> float:
        return self.proceeds_krw - self.cost_krw


@dataclass
class FifoResult:
    sales: list[Sale] = field(default_factory=list)
    lots: dict[int, deque] = field(default_factory=dict)  # asset_id → [수량, 단위 원화 원가]

    def open_cost(self, asset_id: int) -> tuple[float, float]:
        q = sum(lot[0] for lot in self.lots.get(asset_id, ()))
        return q, sum(lot[0] * lot[1] for lot in self.lots.get(asset_id, ()))


def fifo(txs: list[Transaction]) -> FifoResult:
    """사람 단위(계좌 합산) 선입선출. 원화 원가 = (단가 x 수량 + 수수료) x 거래일 환율."""
    res = FifoResult()
    for t in sorted(txs, key=lambda t: (t.trade_date, t.id or 0)):
        lots = res.lots.setdefault(t.asset_id, deque())
        fx = t.fx_rate or 1.0
        if t.kind == "buy" and t.quantity > 0:
            lots.append([t.quantity, (t.quantity * t.price + (t.fee or 0)) * fx / t.quantity])
        elif t.kind == "sell" and t.quantity > 0:
            left, cost = t.quantity, 0.0
            while left > 1e-12 and lots:
                take = min(left, lots[0][0])
                cost += take * lots[0][1]
                lots[0][0] -= take
                left -= take
                if lots[0][0] <= 1e-12:
                    lots.popleft()
            proceeds = (t.quantity * t.price - (t.fee or 0) - (t.tax or 0)) * fx
            res.sales.append(Sale(t.trade_date, t.asset_id, t.quantity, proceeds, cost))
    return res


# ---------- 항목 ----------
@dataclass
class Item:
    key: str
    label: str
    used: float
    limit: float | None
    unit: str = "won"  # won
    action: str = ""
    saving: float = 0.0  # 지금 행동하면 줄일 수 있는 세금 (원, 추정)
    note: str = ""

    @property
    def room(self) -> float | None:
        return None if self.limit is None else max(0.0, self.limit - self.used)

    @property
    def used_pct(self) -> float | None:
        return None if not self.limit else min(999.0, self.used / self.limit * 100)


@dataclass
class Placement:
    asset: str
    account: str
    tax_class: str
    general_tax: str
    suggestion: str
    reason: str
    priority: int  # 1 높음


@dataclass
class TaxReport:
    year: int
    items: list[Item]
    overseas_sales: list[dict]
    overseas_net: float
    overseas_tax: float
    financial_income: float
    harvest: list[dict]
    isa: list[dict]
    placements: list[Placement]
    notes: list[str]
    rules_meta: dict


def _general(accounts: dict[int, Account]) -> set[int]:
    return {a.id for a in accounts.values() if a.account_type not in TAX_ADVANTAGED}


def build_report(year: int, txs: list[Transaction], accounts: dict[int, Account], assets: dict[int, Asset],
                 holdings: list[Holding], profile: Profile, today: date | None = None,
                 deposits: dict[tuple[str, str], float] | None = None) -> TaxReport:
    today = today or date.today()
    rules = load_rules(year)
    ov, dv, pen, isa_r = rules["overseas_stock"], rules["dividend"], rules["pension"], rules["isa"]
    general = _general(accounts)
    tclass = {aid: classify(a) for aid, a in assets.items()}
    items: list[Item] = []
    notes: list[str] = []

    # 1) 해외주식 양도차익 (일반 계좌, 선입선출, 손익 통산)
    foreign_txs = [t for t in txs if t.account_id in general and tclass.get(t.asset_id) == TaxClass.FOREIGN_DIRECT]
    ff = fifo(foreign_txs)
    sales = [s for s in ff.sales if s.trade_date.year == year]
    net = sum(s.gain_krw for s in sales)
    deduction = ov["basic_deduction"]
    ov_tax = round(max(0.0, net - deduction) * ov["rate"])
    harvest, harvest_saving, harvest_action = _harvest(ff, holdings, accounts, assets, general, tclass, net, deduction, ov["rate"])
    items.append(Item("overseas", "해외주식 양도차익", used=max(0.0, net), limit=deduction,
                      action=harvest_action, saving=harvest_saving,
                      note=f"올해 순손익 {net:,.0f}원, 예상 양도세 {ov_tax:,.0f}원 (다음 해 5월 신고)"))

    # 2) 금융소득 (이자 + 배당 + 국내 상장 기타 ETF 매매차익), 일반 계좌
    fin = 0.0
    for t in txs:
        if t.account_id not in general or t.trade_date.year != year:
            continue
        if t.kind in ("dividend", "interest"):
            fin += (t.amount or 0) * (t.fx_rate or 1.0)
    other_etf = fifo([t for t in txs if t.account_id in general and tclass.get(t.asset_id) == TaxClass.KR_OTHER_ETF])
    fin += sum(max(0.0, s.gain_krw) for s in other_etf.sales if s.trade_date.year == year)
    thr = dv["comprehensive_threshold"]
    fin_action = ""
    if fin >= thr * 0.7:
        fin_action = "남은 배당, 이자성 자산을 ISA, 연금계좌로 옮기는 것 검토 (초과분 종합과세)"
    items.append(Item("financial", "금융소득 (이자, 배당)", used=fin, limit=thr, action=fin_action,
                      note="일반 계좌 기준 세전 금액. 국내 상장 기타 ETF 매매차익 포함"))

    # 3) 연금 세액공제
    ps, ps_guess, _ = pension_paid(AccountType.PENSION_SAVINGS, accounts.values(), year, txs, deposits)
    irp, irp_guess, _ = pension_paid(AccountType.IRP, accounts.values(), year, txs, deposits)
    has_pension = any(a.account_type in PENSION for a in accounts.values())
    pc = pension_tax_credit(ps, irp, profile.gross_salary, year, profile.comprehensive_income, profile.salary_only)
    pen_action = ""
    # 낼 세금보다 많이 돌려받을 수는 없음. 총급여나 결정세액을 모르면 한도 그대로
    room, capped = pc.room_left, False
    tax_cap = profile.decided_tax
    if tax_cap is None and profile.gross_salary and profile.salary_only:
        tax_cap = estimate_tax(profile.gross_salary, rules)
    if tax_cap is not None:
        useful = max(0.0, tax_cap * 1.1 - pc.credit) / pc.rate
        room, capped = min(room, useful), useful < room
    if room > 0 and today.year == year:
        where = "연금저축" if pc.room_pension_savings > 0 else "IRP"
        pen_action = f"12월 31일까지 {where} 등에 {room:,.0f}원 더 넣으면 세액공제 {room * pc.rate:,.0f}원 추가"
        if capped:
            pen_action += " (낼 세금 어림값까지)"
    if profile.gross_salary is None and profile.comprehensive_income is None:
        notes.append("총급여를 입력하면 연금 공제율(16.5% 또는 13.2%)을 정확히 계산. 지금은 낮은 공제율로 계산")
    if has_pension or ps or irp:
        items.append(Item("pension", "연금 세액공제 납입", used=ps + irp, limit=pen["combined_limit"], action=pen_action,
                          saving=round(room * pc.rate) if today.year == year else 0.0,
                          note=f"공제율 {pc.rate * 100:.1f}%, 올해 공제 예상 {min(pc.credit, pc.credit if tax_cap is None else tax_cap * 1.1):,.0f}원"
                               + (". 납입액을 적지 않아 매수 금액과 넣었음 표시로 계산" if ps_guess or irp_guess else "")))
    elif today.year == year:
        items.append(Item("pension", "연금 세액공제 납입", used=0.0, limit=pen["combined_limit"],
                          action=f"연금저축, IRP 계좌가 없음. 연 {room:,.0f}원까지 세액공제 효과" + (" (낼 세금 어림값 기준)" if capped else ""),
                          saving=round(room * pc.rate)))

    # 4) ISA
    isa_rows = []
    for a in accounts.values():
        if a.account_type != AccountType.ISA:
            continue
        row = _isa_status(a, year, holdings, txs, tclass, isa_r, pen, profile, today, dv["withholding_rate"])
        isa_rows.append(row)
        items.append(Item(f"isa_contrib_{a.id}", f"ISA 납입 ({a.name})", used=row["contributed_total"],
                          limit=row["contribution_cap_now"], action=row["contrib_action"],
                          note=row["contrib_note"]))
        items.append(Item(f"isa_free_{a.id}", f"ISA 비과세 ({a.name})", used=max(0.0, row["taxable_profit"]),
                          limit=row["tax_free_limit"], action=row["maturity_action"],
                          note=f"해지 시 예상 세금 {row['tax_at_close']:,.0f}원, 일반 계좌였다면 {row['general_tax']:,.0f}원"))
        if row["matured"]:
            notes.append(f"{a.name}: {row['maturity_action']}")

    placements = _placements(holdings, accounts, assets, tclass)
    if not is_rule_set_verified(rules):
        notes.append("일부 세법 수치가 공식 출처 확인 전 (세법 기준 표 참고)")
    if rules["meta"]["fallback"]:
        notes.append(f"{year}년 세법 파일이 없어 {rules['meta']['file_year']}년 기준으로 계산")
    crypto = rules["crypto"]
    if any(c == TaxClass.CRYPTO for c in tclass.values()):
        notes.append(f"코인 과세는 {crypto['taxed_from']} 시작 예정 (연 {crypto['basic_deduction']:,.0f}원 공제, {crypto['rate'] * 100:.0f}%)")

    return TaxReport(
        year=year, items=items,
        overseas_sales=[{"date": s.trade_date.isoformat(), "asset_id": s.asset_id,
                         "name": assets[s.asset_id].name or assets[s.asset_id].symbol, "quantity": s.quantity,
                         "proceeds_krw": round(s.proceeds_krw), "cost_krw": round(s.cost_krw), "gain_krw": round(s.gain_krw)}
                        for s in sales],
        overseas_net=round(net), overseas_tax=ov_tax, financial_income=round(fin), harvest=harvest,
        isa=isa_rows, placements=placements, notes=notes, rules_meta=rules["meta"],
    )


def is_rule_set_verified(rules: dict) -> bool:
    sections = [v for k, v in rules.items() if isinstance(v, dict) and "verified" in v]
    return all(v.get("verified") in ("official", "secondary", True) for v in sections)


def paid_in_year(a: Account, year: int, txs: list) -> tuple[float, bool]:
    """그해 납입액과 어림 여부. 직접 적은 값이 우선, 없으면 그 계좌에서 산 금액으로 어림."""
    typed = ((a.meta or {}).get("contributions") or {}).get(str(year))
    if typed is not None:
        return float(typed), False
    bought = sum((t.quantity * t.price + (t.fee or 0)) * (t.fx_rate or 1.0)
                 for t in txs if t.account_id == a.id and t.kind == "buy" and t.trade_date.year == year)
    return bought, bought > 0


def pension_paid(kind: str, accounts, year: int, txs: list, deposits: dict[tuple[str, str], float] | None = None) -> tuple[float, bool, bool]:
    """그 종류 계좌의 그해 납입액, 어림 여부, 직접 적은 값 여부. 절세와 적립 계획이 함께 씀.

    deposits: {(달 '2026-12', 계좌 종류): 금액} '넣었음' 표시. 같은 달에 산 금액과 겹치므로 더하지 않고 큰 쪽을 씀.
    절세 화면에 그해 납입액을 직접 적었으면 그 값이 우선.
    """
    mine = [a for a in accounts if a.account_type == kind]
    rows = [(a, *paid_in_year(a, year, txs)) for a in mine]
    if any(((a.meta or {}).get("contributions") or {}).get(str(year)) is not None for a in mine):
        return sum(r[1] for r in rows), any(r[2] for r in rows), True
    ids, total = {a.id for a in mine}, 0.0
    for m in range(1, 13):
        bought = sum((t.quantity * t.price + (t.fee or 0)) * (t.fx_rate or 1.0) for t in txs
                     if t.account_id in ids and t.kind == "buy" and (t.trade_date.year, t.trade_date.month) == (year, m))
        total += max(bought, (deposits or {}).get((f"{year}-{m:02d}", kind), 0.0))
    return total, total > 0, False


def _harvest(ff: FifoResult, holdings: list[Holding], accounts, assets, general, tclass, net: float,
             deduction: float, rate: float) -> tuple[list[dict], float, str]:
    """연말 매도 시뮬레이션. 해외 직접 보유분의 미실현 손익(선입선출 원가 기준)으로
    - 공제가 남으면: 이익 종목을 공제 한도까지 팔고 다시 사서 원가를 올림 (앞으로 낼 세금 감소)
    - 이미 공제를 넘었으면: 손실 종목을 팔아 손익 통산 (올해 세금 감소)
    """
    value_now: dict[int, float] = defaultdict(float)
    qty_now: dict[int, float] = defaultdict(float)
    for h in holdings:
        if h.account_id in general and tclass.get(h.asset_id) == TaxClass.FOREIGN_DIRECT and h.quantity > 0:
            value_now[h.asset_id] += h.value_krw
            qty_now[h.asset_id] += h.quantity
    rows = []
    for aid, v in value_now.items():
        q, cost = ff.open_cost(aid)
        if q <= 1e-12:
            continue
        rows.append({"asset_id": aid, "name": assets[aid].name or assets[aid].symbol, "quantity": q,
                     "value_krw": round(v), "cost_krw": round(cost), "unrealized_krw": round(v - cost)})
    rows.sort(key=lambda r: -r["unrealized_krw"])
    room = deduction - net  # 세금 없이 더 실현할 수 있는 이익 (음수면 이미 과세 구간)
    gains = sum(r["unrealized_krw"] for r in rows if r["unrealized_krw"] > 0)
    losses = -sum(r["unrealized_krw"] for r in rows if r["unrealized_krw"] < 0)
    if room > 0 and gains > 0:
        amt = min(room, gains)
        return rows, round(amt * rate), (f"이익 종목에서 {amt:,.0f}원 이익을 연말 전에 실현 후 재매수하면 공제 활용 "
                                          f"(앞으로 세금 약 {amt * rate:,.0f}원 감소, 수수료와 환전 비용 고려)")
    if room < 0 and losses > 0:
        amt = min(-room, losses)
        return rows, round(amt * rate), f"손실 종목을 연말 전에 팔면 올해 양도세 약 {amt * rate:,.0f}원 감소 (손익 통산)"
    return rows, 0.0, ""


_DOMESTIC_EQUITY = (TaxClass.KR_STOCK, TaxClass.KR_EQUITY_ETF)


def _trade_gain(h: Holding) -> float:
    return h.realized_krw + (h.pnl_krw if h.quantity > 0 else 0.0)


def _isa_taxable(mine: list[Holding], tclass) -> float:
    """비과세 한도를 쓰는 순이익 = 배당, 이자 + 과세 자산 손익 통산 + 국내 상장주식 순손실.

    국내 상장주식 매매차익은 원래 비과세라 한도를 쓰지 않고, 전체가 손실일 때만 차감 (증권사 ISA 안내 기준).
    국내주식형 ETF 손실은 증권사마다 설명이 달라 차감하지 않음 (세금을 적게 잡지 않는 쪽).
    """
    total = sum(h.dividends_krw for h in mine)
    total += sum(_trade_gain(h) for h in mine if tclass.get(h.asset_id) not in _DOMESTIC_EQUITY)
    return total + min(0.0, sum(_trade_gain(h) for h in mine if tclass.get(h.asset_id) == TaxClass.KR_STOCK))


def _isa_status(a: Account, year: int, holdings: list[Holding], txs: list[Transaction], tclass, isa_r: dict,
                pen: dict, profile: Profile, today: date, withholding: float) -> dict:
    meta = a.meta or {}
    contrib = {int(y): float(v) for y, v in (meta.get("contributions") or {}).items()}
    total = sum(v for y, v in contrib.items() if y <= year)
    open_year = a.opened_on.year if a.opened_on else (min(contrib) if contrib else year)
    years_open = max(1, year - open_year + 1)
    cap_now = min(isa_r["total_limit"], isa_r["annual_limit"] * years_open)  # 미납입분 이월
    room = max(0.0, cap_now - total)
    variant = meta.get("isa_variant")
    if variant is None and profile.gross_salary is not None:
        variant = "low_income" if profile.gross_salary <= isa_r["low_income_salary"] else "general"
    free = isa_r["tax_free_low_income"] if variant == "low_income" else isa_r["tax_free_general"]

    mine = [h for h in holdings if h.account_id == a.id]
    profit = sum(h.realized_krw + h.dividends_krw + (h.pnl_krw if h.quantity > 0 else 0.0) for h in mine)
    value = sum(h.value_krw for h in mine if h.quantity > 0)
    base = _isa_taxable(mine, tclass)
    tax_close = round(max(0.0, base - free) * isa_r["separate_tax_rate"])
    # 일반 계좌였다면: 배당, 이자 전부 + 기타 ETF 이익은 15.4% (손실과 통산 안 됨), 국내주식형, 국내 주식 매매차익은 비과세
    taxable = sum(h.dividends_krw + (max(0.0, _trade_gain(h)) if tclass.get(h.asset_id) not in _DOMESTIC_EQUITY else 0.0)
                  for h in mine)
    general_tax = round(max(0.0, taxable) * withholding)

    maturity = None
    if a.opened_on:
        try:
            maturity = a.opened_on.replace(year=a.opened_on.year + isa_r["min_years"])
        except ValueError:  # 2월 29일
            maturity = a.opened_on.replace(year=a.opened_on.year + isa_r["min_years"], day=28)
    rate = pension_rate(pen, profile.gross_salary, profile.comprehensive_income, profile.salary_only)
    extra_credit = round(min(value * pen["isa_rollover_extra_rate"], pen["isa_rollover_extra_limit"]) * rate)
    maturity_action = ""
    if maturity and maturity <= today:
        maturity_action = (f"의무기간 지남. 해지하고 60일 안에 연금계좌로 옮기면 추가 세액공제 약 {extra_credit:,.0f}원, "
                           "다시 가입하면 새 한도와 비과세 한도")
    elif maturity:
        maturity_action = f"{maturity.isoformat()} 이후 해지 가능 (연금 이전 시 추가 공제 약 {extra_credit:,.0f}원)"

    contrib_action = ""
    if today.year == year and room > 0:
        contrib_action = f"올해 더 넣을 수 있는 금액 {room:,.0f}원 (미납입분 이월 포함)"
    note = "납입액은 계좌 정보에 연도별로 입력" if not contrib else f"{open_year}년 개설 기준"
    return {"account_id": a.id, "name": a.name, "opened_on": a.opened_on.isoformat() if a.opened_on else None,
            "maturity": maturity.isoformat() if maturity else None, "variant": variant or "general",
            "contributed_total": total, "contribution_cap_now": cap_now, "contribution_room": room,
            "profit": round(profit), "taxable_profit": round(base), "value": round(value), "tax_free_limit": free, "tax_at_close": tax_close,
            "general_tax": general_tax, "saving_vs_general": max(0, general_tax - tax_close),
            "pension_transfer_credit": extra_credit, "contrib_action": contrib_action, "contrib_note": note,
            "maturity_action": maturity_action, "matured": bool(maturity and maturity <= today)}


def _placements(holdings: list[Holding], accounts: dict[int, Account], assets: dict[int, Asset],
                tclass: dict[int, TaxClass]) -> list[Placement]:
    out = []
    has_adv = any(a.account_type in TAX_ADVANTAGED for a in accounts.values())
    for h in holdings:
        if h.quantity <= 0:
            continue
        a, acc, c = assets[h.asset_id], accounts[h.account_id], tclass[h.asset_id]
        adv = acc.account_type in TAX_ADVANTAGED
        name = a.name or a.symbol
        base = {"asset": name, "account": acc.name, "tax_class": LABEL[c], "general_tax": GENERAL_ACCOUNT_TAX[c]}
        if not adv and c in (TaxClass.KR_OTHER_ETF, TaxClass.INTEREST):
            out.append(Placement(**base, suggestion="ISA 또는 연금계좌로",
                                 reason="이익과 분배금이 모두 15.4% 과세되고 금융소득종합과세에 합산. 절세 계좌에서는 과세 이연, 9.9% 또는 연금소득세"
                                 + ("" if has_adv else " (절세 계좌 개설 필요)"), priority=1))
        elif adv and c in (TaxClass.KR_STOCK, TaxClass.KR_EQUITY_ETF):
            out.append(Placement(**base, suggestion="일반 계좌로 (선택)",
                                 reason="일반 계좌에서도 매매차익 비과세. 절세 계좌 한도는 과세되는 자산(해외 ETF, 채권 ETF)에 쓰는 게 유리",
                                 priority=2))
        elif not adv and c == TaxClass.FOREIGN_DIRECT:
            out.append(Placement(**base, suggestion="일반 계좌 유지",
                                 reason="해외 직접 투자는 ISA, 연금에 담을 수 없음. 연 250만 공제를 매년 쓰는 게 핵심 (연말 매도 시뮬레이션 참고)",
                                 priority=3))
        elif c == TaxClass.CRYPTO:
            out.append(Placement(**base, suggestion="유지", reason="2028년까지 비과세. 2029년 과세 시작 전 원가 기준 확인 필요",
                                 priority=3))
        elif not adv and c in (TaxClass.KR_STOCK, TaxClass.KR_EQUITY_ETF, TaxClass.GOLD_SPOT):
            out.append(Placement(**base, suggestion="일반 계좌 유지", reason="매매차익 비과세라 절세 계좌가 필요 없음", priority=3))
    return sorted(out, key=lambda p: p.priority)
