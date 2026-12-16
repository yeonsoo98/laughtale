# laughtale 개발 안내 (에이전트용)

- 개인 프로젝트. 회사 업무 자료와 섞지 않음
- 원칙 4가지(정리, 요약, 기록, 확장성)로 판단: docs/principles.md. 요약 화면은 Poneglyph 명세로: docs/poneglyph.md
- 시작 전: docs/setup.md 를 먼저 읽음 (PC 맞추기, 현재 상태, 정해진 결정, 다음 할 일). 작업 전 `git pull`, 마친 뒤 문서 갱신과 push
- 실행: `cd backend; python -m uv sync; python -m uv run pytest` / `cd web; npm install; npm run build; npm run e2e` (uv 가 PATH 에 없는 PC 가 있어 `python -m uv`)
- DB 구조 변경은 Alembic 마이그레이션으로만. 사용자 데이터는 사본으로 먼저 확인
- 주도주 알고리즘은 연수님이 설명하기 전까지 임의로 만들지 않음. 배포, 결제, 무료 범위도 정해지기 전에 먼저 진행하지 않음
- 새 데이터원: `data/providers/` 에 `MarketDataProvider` 구현 → `data/registry.py` 등록 → `tests/test_providers_network.py` 에 케이스 추가
- 새 증권사: `brokers/` 에 `BrokerAdapter` 구현 → `brokers/registry.py`
- 새 기능 모듈: `modules/<이름>/` (core, data 만 import), API 는 `api/routers/`
- 새 재무 출처: `data/fundamentals/` (AnnualReport 형식), 새 전략: `modules/backtest/strategies.py`, 새 예측 모델: `modules/forecast/models.py`, 주도주: `modules/leaders/` Scorer
- 예측, 백테스트 결과는 항상 기준선과 함께, 미래 정보 차단을 테스트로 확인 (test_backtest_portfolio, test_forecast)
- 세법 수치는 `modules/tax/rules/<연도>.yaml` 에만. 공식 출처 확인 전 `verified: false`
- 비밀값은 `.env` 에만. 실제 키, 계좌번호를 코드, 테스트, 커밋에 넣지 않음
- 문서, 화면 문구: 개조식 종결, 가운뎃점, 긴 대시 문자 쓰지 않음 (쉼표, 괄호, 물결로 대체)
