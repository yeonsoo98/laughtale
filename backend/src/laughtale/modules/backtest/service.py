"""모의 계산용 가격 표. 실제 코드는 data/panel.py (여러 모듈이 함께 쓰므로 data 계층으로 옮김)."""

from laughtale.data.panel import KRW_PROVIDERS, currency_of, load_panel, name_of

__all__ = ["KRW_PROVIDERS", "currency_of", "load_panel", "name_of"]
