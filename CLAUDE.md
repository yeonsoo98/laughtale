# laughtale 개발 안내 (에이전트용)

- 개인 프로젝트. 회사 업무 자료와 섞지 않음
- 원칙 4가지(정리, 요약, 기록, 확장성)로 판단: docs/principles.md. 요약 화면은 Poneglyph 명세로: docs/poneglyph.md
- 시작 전: docs/setup.md 를 먼저 읽음 (PC 맞추기, 현재 상태, 정해진 결정, 다음 할 일). 작업 전 `git pull`, 마친 뒤 문서 갱신과 push
- 실행: `cd backend; python -m uv sync; python -m uv run pytest` / `cd web; npm install; npm run build; npm run e2e` (uv 가 PATH 에 없는 PC 가 있어 `python -m uv`)
- DB 구조 변경은 Alembic 마이그레이션으로만. 사용자 데이터는 사본으로 먼저 확인
- 주도주 알고리즘은 연수님이 설명하기 전까지 임의로 만들지 않음. 배포, 결제도 정해지기 전에 먼저 진행하지 않음. 무료와 유료 기준은 `billing/plans.py` (2026-12-16 확정)
- 새 데이터원: `data/providers/` 에 `MarketDataProvider` 구현 → `data/registry.py` 등록 → `tests/test_providers_network.py` 에 케이스 추가
- 새 증권사: `brokers/` 에 `BrokerAdapter` 구현 → `brokers/registry.py`
- 새 기능 모듈: `modules/<이름>/` (core, data 만 import), API 는 `api/routers/`
- 새 재무 출처: `data/fundamentals/` (AnnualReport 형식), 새 예측 모델: `modules/forecast/models.py`, 주도주: `modules/leaders/` Scorer
- 대상은 투자가 처음인 사회초년생 (2026-12-16 결정). 새 화면은 어려운 말 없이 한 줄 결론부터, 전문 용어는 풀어 씀. 백테스트 기능은 뺐고 다시 넣지 않음
- 화면 디자인 기준: `web/src/styles.css` 맨 위 (흰 바탕, 먹색 글자, 초록 한 색, 빨강과 파랑은 등락 전용, 글꼴 Pretendard). 바꾼 뒤 `web/e2e/out` 캡처로 PC, 휴대폰 확인
- 예측, 모의 계산 결과는 항상 기준선과 함께, 미래 정보 차단을 테스트로 확인 (test_backtest_portfolio, test_forecast)
- 세법 수치는 `modules/tax/rules/<연도>.yaml` 에만. 공식 출처 확인 전 `verified: false`
- 비밀값은 `.env` 에만. 실제 키, 계좌번호를 코드, 테스트, 커밋에 넣지 않음
- 문서, 화면 문구: 개조식 종결, 가운뎃점, 긴 대시 문자 쓰지 않음 (쉼표, 괄호, 물결로 대체)
