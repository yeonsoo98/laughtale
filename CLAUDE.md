# laughtale 개발 안내 (에이전트용)

- 개인 프로젝트. 회사 업무 자료와 섞지 않음
- 원칙 4가지(정리, 요약, 기록, 확장성)로 판단: docs/principles.md. 요약 화면은 Poneglyph 명세로: docs/poneglyph.md
- 실행: `cd backend; uv sync; uv run pytest` / `cd web; npm run build`. 새 PC 설치와 현재 상태: docs/setup.md
- 새 데이터원: `data/providers/` 에 `MarketDataProvider` 구현 → `data/registry.py` 등록 → `tests/test_providers_network.py` 에 케이스 추가
- 새 증권사: `brokers/` 에 `BrokerAdapter` 구현 → `brokers/registry.py`
- 새 기능 모듈: `modules/<이름>/` (core, data 만 import), API 는 `api/routers/`
- 새 재무 출처: `data/fundamentals/` (AnnualReport 형식), 새 전략: `modules/backtest/strategies.py`, 새 예측 모델: `modules/forecast/models.py`, 주도주: `modules/leaders/` Scorer
- 예측, 백테스트 결과는 항상 기준선과 함께, 미래 정보 차단을 테스트로 확인 (test_backtest_portfolio, test_forecast)
- 세법 수치는 `modules/tax/rules/<연도>.yaml` 에만. 공식 출처 확인 전 `verified: false`
- 비밀값은 `.env` 에만. 실제 키, 계좌번호를 코드, 테스트, 커밋에 넣지 않음
- 문서, 화면 문구: 개조식 종결, 가운뎃점, 긴 대시 문자 쓰지 않음 (쉼표, 괄호, 물결로 대체)
