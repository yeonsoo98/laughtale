"""Poneglyph: 어떤 자료든 한 장으로 만드는 범용 요약 형식.

모든 모듈이 쓸 수 있는 공통 계층 (core 와 같은 위치). 명세(spec)가 곧 기록이고, 화면은 web/src/poneglyph 렌더러가 그림.
"""

from laughtale.poneglyph.spec import Chart, Figure, Page, Source, Table

__all__ = ["Chart", "Figure", "Page", "Source", "Table"]
