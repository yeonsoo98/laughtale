"""오늘의 거시경제 카드: 지표마다 최근 값, 전날 대비, 크게 움직였는지, 관련 배우기 개념. 순수 계산.

설명 문장은 숫자만으로 만듦 (기사 본문을 가져오거나 요약하지 않음). 헤드라인은 제목과 링크만 따로.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

SCHEDULE_FILE = Path(__file__).with_name("schedule.yaml")


@dataclass(frozen=True)
class Spec:
    key: str
    name: str
    unit: str  # "원", "%", "%p", "달러", "pt"
    change: str  # "pct" 변화율 | "pp" 차이
    big: float  # 이만큼 넘게 움직이면 '크게' (pct 는 비율, pp 는 %p)
    concept: str | None  # 배우기 개념 id
    source: str


SPECS = [
    Spec("usdkrw", "원/달러 환율", "원", "pct", 0.007, "fx-effect", ""),  # 출처는 그때 쓴 환율로 채움
    Spec("ust2y", "미국 국채 2년", "%", "pp", 0.08, "us-rates", "연준 H.15"),
    Spec("ust10y", "미국 국채 10년", "%", "pp", 0.08, "bond-price", "연준 H.15"),
    Spec("spread", "미국 10년 - 2년", "%p", "pp", 0.08, "yield-spread", "연준 H.15"),
    Spec("ktb10y", "국고채 10년", "%", "pp", 0.06, "rates-read", "한국은행 ECOS"),
    Spec("ndx", "나스닥100", "pt", "pct", 0.015, "leverage-history", "Yahoo (개인 확인용)"),
    Spec("kospi", "코스피", "pt", "pct", 0.015, None, "Yahoo (개인 확인용)"),
    Spec("gold", "국제 금 (온스)", "달러", "pct", 0.012, "krx-gold", "Yahoo 금 선물 (개인 확인용)"),
    Spec("btc", "비트코인", "원", "pct", 0.04, "kimchi-premium", "업비트 (개인 확인용)"),
]
BY_KEY = {s.key: s for s in SPECS}


def indicator(spec: Spec, points: list[tuple[date, float]], source: str | None = None) -> dict | None:
    """points: 날짜 순. 마지막 두 값으로 변화를 구함."""
    pts = [p for p in points if p[1] is not None]
    if len(pts) < 2:
        return None
    (d0, v0), (d1, v1) = pts[-2], pts[-1]
    ch = (v1 / v0 - 1) if spec.change == "pct" and v0 else (v1 - v0)
    return {"key": spec.key, "name": spec.name, "unit": spec.unit, "value": v1, "prev": v0, "date": d1.isoformat(),
            "prev_date": d0.isoformat(), "change": ch, "change_kind": spec.change, "big": abs(ch) >= spec.big,
            "concept": spec.concept, "source": source or spec.source}


def say(ind: dict) -> str:
    """숫자만으로 쓴 한 줄. 예: '원/달러 환율 1,385원, 전날보다 0.8% 올라 크게 움직임'."""
    v, ch = ind["value"], ind["change"]
    val = f"{v:,.0f}{ind['unit']}" if ind["unit"] in ("원", "달러", "pt") else f"{v:.2f}{ind['unit']}"
    if ind["change_kind"] == "pct":
        move = f"{abs(ch) * 100:.1f}%"
    else:
        move = f"{abs(ch):.2f}%p"
    way = "올라" if ch > 0 else "내려" if ch < 0 else "그대로"
    tail = " 크게 움직임" if ind["big"] else ""
    return f"{ind['name']} {val}, 전 거래일보다 {move} {way}{tail}" if ch else f"{ind['name']} {val}, 전 거래일과 같음"


def upcoming(today: date, days: int = 45) -> list[dict]:
    """앞으로 days 일 안의 FOMC, 금통위."""
    sched = yaml.safe_load(SCHEDULE_FILE.read_text(encoding="utf-8"))
    names = {"fomc": "미국 FOMC 금리 결정", "bok": "한국은행 기준금리 결정"}
    out = []
    for k, item in sched.items():
        for d in item["dates"]:
            d = d if isinstance(d, date) else date.fromisoformat(str(d))
            if 0 <= (d - today).days <= days:
                out.append({"date": d.isoformat(), "name": names[k], "source": item["source"], "verified": bool(item.get("verified"))})
    missing = [f"{names[k]} ({item['pending']})" for k, item in sched.items()
               if item.get("pending") and not any(o["name"] == names[k] for o in out)]
    return sorted(out, key=lambda x: x["date"]) + [{"date": None, "name": m, "source": None, "verified": False} for m in missing]


def build(indicators: list[dict], headlines: list[dict], today: date) -> dict:
    big = [i for i in indicators if i["big"]]
    return {
        "day": today.isoformat(), "indicators": indicators, "lines": [say(i) for i in (big or indicators[:3])],
        "big": [i["key"] for i in big], "concepts": sorted({i["concept"] for i in big if i["concept"]}),
        "schedule": upcoming(today), "headlines": headlines,
    }
