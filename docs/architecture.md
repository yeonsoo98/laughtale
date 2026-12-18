# 설계

## 목표
- 1순위: 본인이 매일 잘 쓰는 도구 (자산 현황, 절세, 전략 검증)
- 2순위: 범용성 (자산군, 시장, 증권사 추가가 쉬움)
- 3순위: 향후 서비스화 가능 (다중 사용자, 공개 가입 스위치)

## 계층

| 계층 | 위치 | 역할 | 의존 |
|---|---|---|---|
| 화면 | `web/` | 로그인, 시세, 적립 계획, 포트폴리오, 절세 | API |
| API | `api/` | 입출력 검증, 인증, 모듈 호출 | 모듈, data, auth |
| 모듈 | `modules/*` | 계산 로직 (순수 함수 위주, 테스트 쉬움) | core |
| 데이터 | `data/` | 시세 provider + DB 캐시 | core, db |
| 계좌 연동 | `brokers/` | 증권사별 보유, 현금 조회 | core |
| 저장소 | `db/` | 사용자, 계좌, 종목, 거래 원장, 시세 캐시 | |

## 데이터 흐름
1. 화면에서 종목 선택 → `GET /api/market/bars?provider=..&symbol=..`
2. `data/prices.get_bars` 가 DB 캐시 확인 → 모자란 구간만 provider 호출 → 저장
3. 스케줄러가 장 마감 후(국내 16시, 미국 다음날 7시) 관심 종목 미리 갱신
4. 요약: 거래 원장 → `build_positions` (계좌, 종목별 수량, 원화 원가) → 최근 시세, 환율로 평가 → `onepage.build` 가 한 장 명세 → `PgPage` 가 렌더

## 주요 결정
- 보유 현황은 저장하지 않고 거래 원장(transactions)에서 계산 → 단일 진실 원천. 증권사 동기화 결과는 원장과 대조용
- 시세 캐시는 받은 구간을 통째로 교체 → 장중에 저장된 당일 봉도 장 마감 후 갱신
- 시세 캐시 저장은 별도 세션에서 커밋 (호출 측의 미확정 변경, 예: CSV 미리보기를 같이 저장하지 않게). 잠겨 있으면 저장만 건너뜀
- 기준 환율: 원/달러는 매매기준율 (한국은행 ECOS, `data/fx.py`). 키가 없으면 Yahoo 환율로 대신하고 화면에 표시
- 가격 표 (`data/panel.py`): 여러 종목을 한 통화로 맞춘 일별 표. 매달 모았다면, 레버리지 비교, 예측 검증이 함께 씀 (모듈끼리 직접 부르지 않도록 data 계층)
- 원화 원가: 거래마다 거래일 환율(fx_rate)을 저장, 매도 시 원가를 수량 비례로 차감 → 환차익까지 포함한 원화 수익률. 현재 환율을 못 받으면 마지막 거래 환율로 평가
- 자산 배분: ETF, 펀드는 담은 자산으로 분류 (`modules/portfolio/allocation.py` 키워드, 티커 규칙). TLT 는 채권, 금현물 ETF 는 금
- CSV 가져오기: 1단계 모든 행 검증과 환율 확정 (DB 쓰기 없음) → 2단계 한 번에 넣고 원장 검증 → 전부 저장 또는 전부 취소
- 절세: 세율, 한도는 `modules/tax/rules/<연도>.yaml` 에만 (항목별 verified: official, secondary, false 와 출처). 연도 파일이 없으면 직전 연도 파일로 계산하고 화면에 표시
  - 과세 구분(`modules/tax/classify.py`): 일반 계좌 기준 과세 방식. 국내 상장 ETF 는 국내주식형만 매매차익 비과세 (이름 키워드 판단)
  - 해외주식 양도차익은 사람 단위 선입선출 (평가 화면의 이동평균 원가와 다를 수 있음)
  - 절세 계좌 납입액은 원장에 입금 기록이 없어 계좌 정보(meta.contributions)에 연도별로 직접 입력
- 종목 소유: `assets.owner_id` 0 은 시세 있는 공용 종목, 그 외는 직접 등록한 사용자. 조회는 `accounts.visible_asset`, 등록은 `get_or_create_asset` 만 사용
- 로그인 없이 열린 API: `api/routers/public.py` (정해진 종목만, 5개까지, IP 별 횟수 제한, 결과 캐시)
- 마이그레이션 안전: SQLite 는 열 추가 시 표를 재생성하는데 외래키가 켜져 있으면 자식 행이 CASCADE 로 지워짐 → 마이그레이션 동안 외래키를 끄고 끝나면 무결성 검사 (`db/base.migration_guard`, 테스트 `test_migrations.py`)
- 요약 화면: 백엔드가 Poneglyph 명세(JSON)를 만들고 웹은 그리기만. 같은 명세를 기록(poneglyph_records)으로 저장해 날짜별 비교, 에이전트 분석에 사용
- 인증: argon2 해시, JWT 를 httpOnly + SameSite=Lax 쿠키로. 같은 IP+아이디 5회 실패 시 5분 잠금. 공개 가입 기본 허용 (첫 가입자 관리자, IP당 1시간 5개), 본인만 쓰려면 LT_ALLOW_SIGNUP=false
- 계정: 로그인, 이메일 확인, 비밀번호 재설정 토큰은 종류(typ)를 구분해 서로 바꿔 쓸 수 없음. 비밀번호가 바뀌면 users.session_version 을 올려 예전 로그인과 재설정 링크를 무효로. 재설정 메일은 확인된 이메일에만
- 이용권: `billing/plans.py` 에 가격과 기능 목록, 라우터에 `requires("기능")`. LT_ENFORCE_PLANS=false 면 제한 없음
- DB: 운영 PostgreSQL, 개발 SQLite (같은 SQLAlchemy 모델). 스키마는 Alembic (`db/migrations/versions`), 서버 시작 시 자동 upgrade. 예전 create_all DB 는 기준선(0001)으로 표시 후 올림
  - 모델 바꾼 뒤: `cd backend; uv run alembic revision --autogenerate -m "설명"` → 생성 파일 확인 → 커밋
- 백업: 표를 JSON(gzip) 으로 (DB 종류 무관, 시세 캐시 제외). `uv run laughtale backup`, 복원은 빈 DB 에 `uv run laughtale restore 파일`. 스케줄러가 매일 03:30, 최근 14개 보관 (LT_BACKUP_DIR, LT_BACKUP_KEEP). 데스크탑에서는 백업 폴더를 개인 클라우드 동기화 폴더로 지정 권장
- 수익률 추이: 스냅샷 없이 원장 + 과거 시세로 재계산 → 과거 거래를 고쳐도 추이가 바로 맞춰짐. 기간 수익률은 시간가중(TWR)
- 적립 (`modules/saving/`): 계산은 plan(환급, 한도), dca(매달 모았다면), progress(실천) 세 파일로 나누고 DB, 네트워크를 쓰지 않음
- 모의 체결 (`modules/backtest/`): 배당 반영 가격 표와 체결 엔진만 남김. 엔진이 체결일 전날까지만 잘라 넘기므로 미래 참조가 구조적으로 불가능 (테스트로 확인)
  - 가격: Yahoo 는 배당 재투자 가격(adj close, 캐시에 함께 저장, 예전 캐시는 한 번 다시 받음), KRX, Upbit 는 가격만 → 결과에 표시
  - 원화 기준이면 달러 자산 x 그날 원/달러. Yahoo 환율의 하루짜리 튐은 `data/clean.remove_spikes` 로 보정
  - 변동성, 샤프는 주간 수익률로 (일별 잡음, 휴장일 차이에 덜 흔들림), 낙폭은 일별
  - 새 전략: `strategies.py` 에 클래스(lookback_days, assets, __call__) + `from_spec` 한 줄, 프리셋은 `presets.py`
- 재무 (`data/fundamentals/`): 출처마다 다른 형식을 AnnualReport(연간 표)로. 미국은 SEC companyfacts (태그가 해마다 바뀌어 후보 태그를 해별로 채움), 국내는 DART 키가 있으면 DART, 없으면 Yahoo. `fundamental_snapshots` 에 JSON 으로 캐시, 갱신 실패 시 예전 값
- 가치평가 (`modules/valuation/`): 현재 배수는 최신 발행 주식 수, 과거 PER 은 결산일 종가 x 그해 주식 수 (출처가 재작성한 값에는 그 뒤 분할만 빠져 있어 '나중 분할' 곱한 후보 중 지금 주식 수에 가까운 값). DCF 기본 가정: 기준 FCF 최근 3년 평균, 성장률 매출 5년 연복리 (0~15% 로 제한), 할인율 9% (원화 10%), 영구 2.5% (원화 2%)
- 예측 (`modules/forecast/`): 백테스트 모듈을 직접 씀 (예측은 백테스트로 검증한다는 원칙, 모듈 간 의존의 유일한 예외). i 일에 학습할 때 라벨이 i 일 종가로 확정된 표본(s + h <= i)만 사용. 겹치는 라벨 때문에 검정은 유효 표본 N/h 로. 신호는 SignalStrategy 로 백테스트 엔진에 그대로 넣음 (전날 신호, 다음 날 체결)
- 관심 종목 (`modules/watch/`): 추천 묶음은 코드에 (DB 무관, 어느 PC 에서나 버튼 한 번). 비상장은 수동 자산 (시세 없음)
- 주도주 (`modules/leaders/`): Scorer 계약만 정의 (입력 후보 키, 출력 점수와 근거). 등록된 알고리즘이 없으면 화면은 준비 중 표시
- 차트: TradingView lightweight-charts (Apache 2.0, 상업 이용 가능, 화면에 TradingView 로고 표기 조건)
- 색상: 한국식 (상승 빨강, 하락 파랑)

## 배포 (Windows 데스크탑)
- Docker Compose: db(PostgreSQL 17), api, scheduler, web(nginx)
- 외부 접속: Tailscale (공유기 포트 개방 없음). HTTPS 가 필요하면 Tailscale Serve, 그때 `LT_COOKIE_SECURE=true`
- 백업: `pgdata` 볼륨을 `pg_dump` 로 주기 백업 (1단계에서 스크립트 추가)

## 서비스화 시 추가할 것
- 가입 시 봇 방지(캡차). 그 외 공개 전 할 일은 [product-plan.md](product-plan.md)
- 잠금 카운터를 Redis 로 (다중 프로세스)
- 유료 데이터 라이선스 검토 (yfinance 등 비공식 데이터는 상업 서비스에 부적합)
- 투자자문업 등록 여부 검토 (개별 종목 추천 기능을 유료로 제공하는 경우)

# 배우기 (금융 개념)

- 한 개념 한 쪽: `web/src/pages/learn/<id>.tsx`, 목록과 순서는 `web/src/lib/concepts.ts`. 주소 `/learn/<id>`, 로그인 없이 열림 (알아보기, 무료)
- 같은 틀 `components/LearnPage.tsx`: 한 줄 정의, 그림, 내 돈과는, 숫자로 보기(바꿔 볼 수 있음), 조심할 점, 출처와 기준일. 확인 못 한 항목은 "확인 중"
- 계산은 서버 순수 함수 (`modules/tax/gold.py` 등), 화면용 공개 API 는 `api/routers/learn.py` (`/api/public/...`, 입력 저장 안 함)
- 금 비교의 세율은 `rules/<연도>.yaml` 의 gold.krx (공식 확인), 수수료는 gold.fees (증권사마다 달라 예시값, verified: false)
- 개념 묶음: 금 (krx-gold), 환율 (fx-effect, fx-hedge, kimchi-premium), 채권 (6쪽), 미국 금리 (us-rates, yield-spread), 레버리지 (5쪽)
- `modules/macro/` (순수 계산, core 와 data 만 사용)
  - premium.py: 김치프리미엄 (같은 시각 정렬: 업비트 일봉 = Coinbase UTC 0시 일봉), 로그인 + LT_PERSONAL_SOURCES 일 때만
  - bond.py: 채권 가격, 듀레이션, 볼록성 / `modules/tax/irp.py`: IRP 위험자산 70% 판정 (시행규칙, 감독규정)
  - rates.py: 장단기 금리차, 역전 구간, 경기침체 날짜 (NBER, verified: false 로 화면에 확인 중)
  - leverage.py: 일별 L배 모의 = 지수 수익 x L - 보수 - (L-1) x 연준 3개월 금리, 실제 ETF 와 비교 / leverage_rules.yaml: 규제 원문 링크
- 오늘의 거시경제 (`/learn` 맨 위, 무료)
  - 카드 하루 한 장을 DB `macro_cards` 에 저장 (마이그레이션 0012). 스케줄러 화~토 07:30 다시 만들고, 없으면 첫 요청 때 만듦
  - daily.py: 지표별 최근 값, 전 거래일 대비, '크게' 기준, 숫자로만 쓴 한 줄, 관련 개념 링크 / schedule.yaml: FOMC, 금통위 (원문 확인한 날짜만)
  - 헤드라인은 `data/news.py` 에서 제목과 링크만 (연준 보도자료, 공공 저작물). 기사 본문은 가져오지 않음
  - comment.py: Claude API (claude-opus-5-5, effort low) 에 지표 숫자만 보내 한 줄. LT_ANTHROPIC_API_KEY 가 없으면 만들지 않고 화면에서 칸을 숨김. 화면에 'AI 가 숫자만 보고 쓴 문장' 표시

