"""주도주 찾기 (자리만 마련, 알고리즘은 연수님과 정한 뒤 구현).

계약 (구현할 때 이 모양만 지키면 화면, API 는 그대로):
- 입력: 후보 종목 키 목록 (기본: 관심 종목), 기준일
- 출력: LeaderResult 목록 (점수 높은 순), 점수를 만든 근거 항목별 값
- 새 알고리즘: Scorer 를 구현해 SCORERS 에 등록
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from sqlalchemy.orm import Session


@dataclass
class LeaderResult:
    key: str
    name: str
    score: float
    reasons: dict[str, float] = field(default_factory=dict)  # 근거 항목 → 값 (화면 표의 열)


class Scorer(Protocol):
    name: str
    label: str

    def rank(self, db: Session, keys: list[str], asof: date) -> list[LeaderResult]: ...


SCORERS: dict[str, Scorer] = {}  # 아직 없음
