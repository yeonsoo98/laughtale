# laughtale

사회초년생이 매달 꾸준히 모으도록 돕는 개인 자산 서비스. 연금저축, ISA, IRP, 미국 주식에 얼마씩 넣을지 정하고, 지켰는지 확인.
개인 데스크탑(Windows)에 띄워 서버처럼 사용, 로그인 후 접속.

원칙 4가지: 정리 (진짜 필요한 것만), 요약 (한 장, 한 페이지, 한 표), 기록 (데이터로 남김), 확장성 (모듈화). 상세: [docs/principles.md](docs/principles.md)
요약 화면은 범용 요약 모듈 Poneglyph로 만듦: [docs/poneglyph.md](docs/poneglyph.md)

## 기능 (단계별)

| 단계 | 모듈 | 상태 |
|---|---|---|
| 0 | 뼈대, 로그인, 데이터 수집 (국내, 미국, 코인, 채권, 금, 원자재, 환율) | 완료 |
| 1 | 포트폴리오 (계좌, 거래, 원화 평가, 비중, 수익률 추이), 관심 종목, 백업 | 완료 (증권사 연동은 데스크탑에서) |
| 2 | 절세 (연금저축, IRP, ISA, 해외주식 양도세, 금융소득) | 완료 |
| 3 | 적립 (적립 계획과 환급 계산, 이번 달 실천, 매달 모았다면, 쉬운 설명) | 완료 |
| 4 | 적정주가 확인 (지금 가격이 평소보다 비싼지) | 완료 |
| 6 | 금융 개념 배우기 (한 개념 한 쪽, 같은 틀): 금현물, 환율과 김치프리미엄, 채권, 미국 금리, 레버리지, 오늘의 거시경제 카드 | 완료 (무료) |
| 5 | ML 예측 검증 | 코드만 유지, 메뉴에서 뺌 |
| 제품화 | 소개, 요금, 이메일 확인, 비밀번호 찾기, 탈퇴, 이용권 구분 | 진행 중 ([계획](docs/product-plan.md)) |
| 다음 | 주도주 찾기 | 자리만 마련 |

다른 PC 에서 이어서 하기: [docs/setup.md](docs/setup.md)

## 구조

```
backend/   Python 3.12, FastAPI
  src/laughtale/
    core/       설정, 공통 타입
    db/         SQLAlchemy 모델 (PostgreSQL, 개발 시 SQLite)
    auth/       비밀번호 해시(argon2), 세션 토큰(JWT, httpOnly 쿠키)
    data/       시세 provider (yahoo, krx, upbit, ecos, fedboard, datagokr, coinbase), 재무 (sec, dart, yahoo) + DB 캐시
    brokers/    증권사 계좌 연동 (toss, kis)
    modules/    portfolio, saving, tax, backtest(가격 표, 모의 체결), valuation, forecast, watch, leaders
    api/        HTTP API
    scheduler/  장 마감 후 시세 갱신
web/       React + TypeScript + Vite, 차트는 TradingView lightweight-charts
docker/    배포용 Dockerfile, nginx
docs/      설계 문서
```

작업 기록: [docs/worklog.md](docs/worklog.md), 상세 설계: [docs/architecture.md](docs/architecture.md), 데이터 출처: [docs/data-sources.md](docs/data-sources.md), 로드맵: [docs/roadmap.md](docs/roadmap.md)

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
python -m pip install uv
cd backend; python -m uv sync; python -m uv run laughtale create-user <아이디> --admin; cd ..
cd web; npm install; cd ..
.\scripts\dev.ps1        # API :8000, 화면 :5173
```

테스트

```powershell
cd backend
python -m uv run pytest            # 오프라인 테스트
python -m uv run pytest -m network # 실제 외부 API 호출 확인
cd ..\web; npm run e2e              # 실제 브라우저 기능 테스트
```

## 원칙

- 모듈은 서로 직접 부르지 않고 `core`, `data` 만 사용 → 하나씩 추가, 교체 가능
- 시장, 증권사는 어댑터 하나 추가로 확장 (`data/providers`, `brokers`)
- 세법 수치는 코드가 아니라 `modules/tax/rules/<연도>.yaml` 에서 관리, 공식 출처 확인 후 `verified: true`
- 모든 사용자 데이터는 `user_id` 로 분리 (향후 다중 사용자 서비스 대비)
- API 키, 비밀번호는 `.env` 에만 (git 금지)
