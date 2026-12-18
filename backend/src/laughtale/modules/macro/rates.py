"""장단기 금리차와 역전. 순수 계산.

RECESSIONS: 미국 경기침체 기간 (NBER 경기 정점 다음 달 ~ 저점 달). 원문(nber.org)이 자동 조회를 막아
아직 원문으로 확인하지 못함 → RECESSIONS_VERIFIED = False, 화면에 '확인 중'. 확인되면 True 로.
"""

from datetime import date

RECESSIONS_VERIFIED = False
RECESSIONS = [  # (정점 달, 저점 달)
    ("1969-12", "1970-11"), ("1973-11", "1975-03"), ("1980-01", "1980-07"), ("1981-07", "1982-11"),
    ("1990-07", "1991-03"), ("2001-03", "2001-11"), ("2007-12", "2009-06"), ("2020-02", "2020-04"),
]
NBER_URL = "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"


def spread(long: dict[date, float], short: dict[date, float]) -> list[tuple[date, float]]:
    """같은 날 값이 둘 다 있는 날만. 장기 - 단기 (%p)."""
    return [(d, long[d] - short[d]) for d in sorted(long) if d in short]


def inversions(points: list[tuple[date, float]], min_days: int = 20) -> list[dict]:
    """금리차가 0 아래로 내려간 구간. min_days 영업일 이상 이어진 것만 (하루 이틀 깜빡임 제외)."""
    out, run = [], []
    for d, v in points + [(date.max, 1.0)]:
        if v < 0:
            run.append((d, v))
            continue
        if len(run) >= min_days:
            out.append({"start": run[0][0], "end": run[-1][0], "days": len(run), "low": min(x[1] for x in run)})
        run = []
    return out


def months_to_recession(start: date) -> int | None:
    """역전 시작부터 그다음 경기침체 시작(정점 달)까지 달 수. 침체 기간 안에서 시작했으면 0, 그 뒤 침체가 없으면 None."""
    at = (start.year, start.month)
    for peak, trough in RECESSIONS:
        y, m = map(int, peak.split("-"))
        if (y, m) <= at <= tuple(map(int, trough.split("-"))):
            return 0
        if (y, m) >= at:
            return (y - start.year) * 12 + (m - start.month)
    return None
