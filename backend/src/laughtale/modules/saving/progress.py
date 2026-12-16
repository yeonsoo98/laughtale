"""적립 실천: 달마다 얼마를 넣었는지 ('넣었음' 표시와 거래 원장). 계좌 종류별로 계획과 비교."""

from collections import defaultdict
from datetime import date

from laughtale.modules.saving.plan import BUCKETS


def bucket_of(account_type: str) -> str:
    return account_type if account_type in BUCKETS else "general"


def progress(rows: list[tuple[date, str, float]], plan: dict | None, today: date,
             deposits: dict[tuple[str, str], float] | None = None, months: int = 12) -> dict:
    """rows: (매수일, 계좌 종류, 원화 금액). deposits: {(달, 계좌 종류): 금액} '넣었음' 표시.

    넣은 돈으로 산 것이 거래에도 있으면 같은 돈이므로, 달과 계좌 종류마다 둘 중 큰 쪽만 셈.
    """
    plan, marks = plan or {}, deposits or {}
    y, m, keys = today.year, today.month, []
    for _ in range(months):
        keys.append(f"{y}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    keys.reverse()
    bought: dict[tuple[str, str], float] = defaultdict(float)
    for d, kind, won in rows:
        bought[(f"{d.year}-{d.month:02d}", bucket_of(kind))] += won
    history = []
    for k in keys:
        buckets = [{"key": b, "goal": plan.get(b) or 0, "done": round(max(bought[(k, b)], marks.get((k, b), 0))),
                    "marked": round(marks.get((k, b), 0))} for b in BUCKETS]
        history.append({"month": k, "amount": sum(b["done"] for b in buckets), "buckets": buckets})
    # 이번 달은 아직 안 넣었어도 끊긴 것으로 보지 않음
    done = [h["amount"] > 0 for h in history]
    streak = 0
    for x in reversed(done if done[-1] else done[:-1]):
        if not x:
            break
        streak += 1
    return {"month": keys[-1], "streak": streak, "history": history, "buckets": history[-1]["buckets"],
            "goal": sum(plan.get(k) or 0 for k in BUCKETS), "done": history[-1]["amount"]}
