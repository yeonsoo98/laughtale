"""한 장 명세 스키마. 규칙: 결론 한 줄 + 한 표 + 차트 최대 4개, 모든 숫자에 출처."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Tone = Literal["up", "down", "neutral"]
Format = Literal["text", "number", "won", "pct", "signed_pct", "qty"]


class Figure(BaseModel):
    """결론 문장 안에 들어가는 핵심 수치. lead 의 {key} 자리에 들어감."""

    key: str
    label: str
    value: float | str
    format: Format = "number"
    tone: Tone = "neutral"


class Column(BaseModel):
    key: str
    label: str
    format: Format = "text"
    tone_by_sign: bool = False  # 양수 빨강, 음수 파랑
    bar: bool = False  # 셀 안 막대


class Table(BaseModel):
    title: str
    note: str = ""
    columns: list[Column]
    rows: list[dict]
    total: dict | None = None  # 합계 행


class Chart(BaseModel):
    kind: Literal["hbar", "line", "dumbbell", "scatter", "heatmap"]
    title: str
    note: str = ""
    # hbar: [{label, value, group?}] / line: [{series, date, value}] / dumbbell: [{label, a, b}]
    data: list[dict]
    format: Format = "number"


class Source(BaseModel):
    name: str
    method: str = ""
    url: str = ""


class Page(BaseModel):
    title: str
    asof: date
    subtitle: str = ""
    lead: str  # "{n_down}개가 하락" 처럼 {key} 로 figures 참조
    figures: list[Figure] = []
    table: Table | None = None
    charts: list[Chart] = Field(default_factory=list, max_length=4)
    insights: list[str] = Field(default_factory=list, max_length=5)
    sources: list[Source] = []
    empty: str = ""  # 데이터가 없을 때 보여줄 안내

    @field_validator("lead")
    @classmethod
    def lead_one_line(cls, v: str) -> str:
        if "\n" in v.strip():
            raise ValueError("결론은 한 줄")
        return v
