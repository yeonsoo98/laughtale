"""IRP 안의 위험자산 비율 어림 (법정 한도 70%, 근퇴법 시행규칙 제10조).

증권사가 상품마다 위험, 안전을 정해 알려 주므로 여기 결과는 어림. 이름과 자산군으로 나눔:
- safe: 현금성(예금, 원리금보장)
- likely_safe: 국내 상장 국내 채권 ETF, 펀드 (주식 50% 미만 증권형은 한도 밖, 감독규정 제11조)
- check: 해외 채권(환헤지 없는 해외 채권 ETF 는 위험자산인 경우가 많음), TDF 처럼 상품별로 다른 것
- risky: 주식, 주식형 ETF, 금, 원자재 등
- not_allowed: 레버리지, 인버스 (감독규정 제9조, IRP 에서 살 수 없음)
"""

from dataclasses import dataclass

from laughtale.core.types import AssetClass

LEVERAGE_WORDS = ("레버리지", "인버스", "2x", "3x", "ultra", "bear")
FOREIGN_WORDS = ("미국", "해외", "글로벌", "us ", "treasury", "선진국", "신흥국")


@dataclass
class Item:
    name: str
    cls: AssetClass  # allocation_class (ETF 는 담은 자산으로)
    currency: str
    value: float


def kind_of(i: Item) -> str:
    n = f" {i.name.lower()} "
    if any(w in n for w in LEVERAGE_WORDS):
        return "not_allowed"
    if i.cls == AssetClass.CASH:
        return "safe"
    if "tdf" in n:
        return "check"
    if i.cls == AssetClass.BOND:
        foreign = any(w in n for w in FOREIGN_WORDS) or i.currency != "KRW"
        if foreign and "(h)" not in n:
            return "check"
        return "likely_safe"
    return "risky"


def mix(items: list[Item], rules: dict) -> dict:
    lim = rules["irp_assets"]["risky_limit"]
    sums = {k: 0.0 for k in ("safe", "likely_safe", "check", "risky", "not_allowed")}
    rows = []
    for i in items:
        k = kind_of(i)
        sums[k] += i.value
        rows.append({"name": i.name, "kind": k, "value": round(i.value)})
    total = sum(sums.values())
    if total <= 0:
        return {"total": 0, "sums": sums, "rows": [], "limit": lim, "risky_min": 0.0, "risky_max": 0.0, "status": "empty"}
    lo = (sums["risky"] + sums["not_allowed"]) / total
    hi = (sums["risky"] + sums["not_allowed"] + sums["check"]) / total
    status = "over" if lo > lim + 1e-9 else "maybe_over" if hi > lim + 1e-9 else "ok"
    return {"total": round(total), "sums": {k: round(v) for k, v in sums.items()}, "rows": sorted(rows, key=lambda r: -r["value"]),
            "limit": lim, "risky_min": lo, "risky_max": hi, "status": status,
            "room": round(max(0.0, lim * total - sums["risky"] - sums["not_allowed"] - sums["check"]))}
