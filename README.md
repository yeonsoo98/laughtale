# laughtale

개인 자산 관리 및 분석 플랫폼. 주식(국내, 미국), 코인, 채권, 금, 원자재를 한 곳에서 보고 분석.
개인 데스크탑(Windows)에 띄워 서버처럼 사용, 로그인 후 접속.

원칙 4가지: 정리 (진짜 필요한 것만), 요약 (한 장, 한 페이지, 한 표), 기록 (데이터로 남김), 확장성 (모듈화). 상세: [docs/principles.md](docs/principles.md)
요약 화면은 범용 요약 모듈 Poneglyph로 만듦: [docs/poneglyph.md](docs/poneglyph.md)

## 기능 (단계별)

| 단계 | 모듈 | 상태 |
|---|---|---|
| 0 | 뼈대, 로그인, 데이터 수집 (국내, 미국, 코인, 채권, 금, 원자재, 환율) | 완료 |
| 1 | 포트폴리오 (계좌, 거래, 평가, 비중, 리밸런싱), 증권사 연동 (토스, 한국투자) | 예정 |
| 2 | 절세 (연금저축, IRP, ISA, 해외주식 양도세, 배당, 금융소득종합과세) | 연금 세액공제 계산만 |
| 3 | 백테스트 (전략 라이브러리, 다자산 포트폴리오) | 이동평균 교차 1종 |
| 4 | 가치평가 (DCF, 상대가치, 재무 데이터 수집) | DCF 함수만 |
| 5 | ML 예측 (백테스트로 검증 후 노출) | 인터페이스만 |

## 구조

```
backend/   Python 3.12, FastAPI
  src/laughtale/
    core/       설정, 공통 타입
    db/         SQLAlchemy 모델 (PostgreSQL, 개발 시 SQLite)
    auth/       비밀번호 해시(argon2), 세션 토큰(JWT, httpOnly 쿠키)
    data/       시세 provider (yahoo, krx, upbit, fred) + DB 캐시
    brokers/    증권사 계좌 연동 (toss, kis)
    modules/    portfolio, tax, backtest, valuation, forecast
    api/        HTTP API
    scheduler/  장 마감 후 시세 갱신
web/       React + TypeScript + Vite, 차트는 TradingView lightweight-charts
docker/    배포용 Dockerfile, nginx
docs/      설계 문서
```

상세 설계: [docs/architecture.md](docs/architecture.md), 데이터 출처: [docs/data-sources.md](docs/data-sources.md), 로드맵: [docs/roadmap.md](docs/roadmap.md)

## 서버로 실행 (개인 데스크탑, Docker)

1. Docker Desktop 설치
2. `.env.example` 을 `.env` 로 복사 후 `LT_DB_PASSWORD`, `LT_SECRET_KEY` 설정
3. 실행 (처음 가입한 계정이 관리자, 또는 아래 명령으로 생성)
   ```powershell
   docker compose up -d --build
   docker compose exec api laughtale create-user <아이디> --admin
   ```
4. http://localhost:8080 접속 후 로그인
5. 외부 접속은 포트포워딩 대신 Tailscale 권장 (폰, 노트북에 설치 후 `http://<데스크탑이름>:8080`)

## 개발 모드 (Docker 없이)

```powershell
pip install uv
cd backend; uv sync; uv run laughtale create-user <아이디> --admin; cd ..
cd web; npm install; cd ..
.\scripts\dev.ps1        # API :8000, 화면 :5173
```

테스트

```powershell
cd backend
uv run pytest            # 오프라인 테스트
uv run pytest -m network # 실제 외부 API 호출 확인
```

## 원칙

- 모듈은 서로 직접 부르지 않고 `core`, `data` 만 사용 → 하나씩 추가, 교체 가능
- 시장, 증권사는 어댑터 하나 추가로 확장 (`data/providers`, `brokers`)
- 세법 수치는 코드가 아니라 `modules/tax/rules/<연도>.yaml` 에서 관리, 공식 출처 확인 후 `verified: true`
- 모든 사용자 데이터는 `user_id` 로 분리 (향후 다중 사용자 서비스 대비)
- API 키, 비밀번호는 `.env` 에만 (git 금지)
