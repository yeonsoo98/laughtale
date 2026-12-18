# 다른 PC 에서 이어서 하기

회사 노트북, 개인 노트북, 개인 데스크탑 어디서든 같은 상태로 개발, 실행하기 위한 안내.
사람과 에이전트(Claude Code) 모두 이 순서대로 진행.

## 바로 이어서 하기

| 상황 | 할 일 |
|---|---|
| 이 저장소를 이미 받아 둔 PC | 아래 A |
| 처음 쓰는 PC | 2, 3, 4번 순서대로. 쓰던 데이터가 필요하면 4번의 계정 만들기는 건너뛰고 6번 |

A. 이미 받아 둔 PC

```powershell
cd laughtale
git status                                        # 올리지 않은 변경이 있으면 먼저 정리
git pull
mkdir var\before -Force; Copy-Item var\laughtale.db* var\before   # 서버를 끈 상태에서, DB 가 없으면 건너뜀
cd backend; python -m uv sync; cd ..
cd web; npm install; cd ..
.\scripts\dev.ps1
```

- `laughtale.db`, `-wal`, `-shm` 은 한 묶음. 최근 변경이 `-wal` 에 남아 있을 수 있어 `.db` 하나만 복사하면 빠질 수 있음
- DB 사본을 먼저 두는 이유: 서버를 켜면 DB 구조가 자동으로 0011 까지 올라가고 0009 는 되돌릴 수 없음
- 구조를 올린 DB 는 예전 코드에서 열지 않음. 모든 PC 의 코드를 같이 맞춤

작업을 마칠 때

1. 5번 테스트 통과 확인
2. 달라진 상태와 할 일을 이 문서와 [roadmap.md](roadmap.md) 에 반영
3. 커밋 후 push. 올리지 않은 코드는 다른 PC 에서 보이지 않음
4. 관심 종목, 거래 같은 데이터도 옮기려면 6번 (git 으로는 옮겨지지 않음)

## 1. 지금 상태 (2026-12-16)

| 단계 | 내용 | 상태 |
|---|---|---|
| 0 | 뼈대, 로그인(공개 가입), 시세 수집 (국내, 미국, 코인, 채권, 금, 원자재, 환율) | 완료 |
| 0.5 | Poneglyph 한 장 요약 (결론 한 줄, 한 표, 차트, 기록 저장) | 완료 |
| 1 | 포트폴리오 (계좌, 거래, CSV, 원화 평가, 비중, 수익률 추이, 관심 종목, 백업) | 완료, 증권사 연동과 Docker 배포는 데스크탑에서 |
| 2 | 절세 (해외주식 양도세, 금융소득, ISA, 연금 세액공제, 계좌 배치) | 완료 |
| 3 | 적립: 적립 계획과 환급 계산 (`/plan`), 이번 달 넣었음 버튼과 올해 쌓은 환급액, 매달 모았다면 (`/try`), 계좌 기준 한눈에와 쉬운 설명 (`/learn`). 백테스트는 제거 | 완료 |
| 4 | 적정주가 확인 (`/valuation`): 과거 PER 범위와 비교해 싼 편, 평소 수준, 비싼 편. DCF 는 API 와 코드만 남김 | 완료 |
| 5 | 예측 검증 | 완료, 초보자 대상이라 메뉴에서 뺌 (`/forecast` 주소로는 열림) |
| 제품화 | 소개와 요금, 이메일 계정, 탈퇴, 이용권 구분, 가입 없이 해보는 계산, 전체 화면 새 디자인, 브라우저 기능 테스트 | 화면과 기능 완료, 배포와 결제는 나중 |
| 다음 | 주도주 찾기 | 연결 구조만, 메뉴에서 뺌 (알고리즘 정한 뒤 구현) |

정해진 결정 (다시 묻지 않음)

| 항목 | 결정 |
|---|---|
| 대상 | 금융, 투자가 어려운 사회초년생. 꾸준한 월 적립 중심 (연금저축 월 50만원, ISA, IRP, 미국 직접투자 250만원 공제, 금, 코인, 채권) |
| 빼기로 한 것 | 백테스트, 어려운 가치평가 화면 |
| 요금 | 월 5,900원, 연 59,000원, 요금제 하나 |
| 순서 | 시스템 완성 → 제품화 → 배포 → 공개, 홍보 |
| 시세 데이터 | 다 만들 때까지 무료 출처. 외부 공개 전에 상업 이용 가능한 출처로 교체 |
| 무료와 유료 | 알아보고 계획 세우기는 무료, 매달 지키고 챙기기는 유료 (2026-12-16 확정, [product-plan.md](product-plan.md) 2번). 공개 전까지 `LT_ENFORCE_PLANS=false` |
| 홍보 (유튜브, 쇼츠) | 나중에 결정 |
| 주도주 알고리즘 | 연수님이 설명한 뒤 구현 |

바로 할 수 있는 다음 일

- 품질 진단 2단계 나머지: 처음 질문 3~5개와 첫 결과 한 장, 홈 다시 구성, 용어 한 줄 설명, 메뉴 줄이기 ([quality-audit.md](quality-audit.md), 시작 전 승인 필요)
- 소개 화면 "매달 모았다면" 표의 휴대폰 수익률 칸 잘림, 이용권 잠금 화면을 켠 상태로 눈으로 확인
- CSV 로 처음 등록된 공용 종목 이름을 출처 이름으로 교체 (공개 전 필수)
- 실제로 써 보며 불편한 점 정리, 2027년 세법 파일의 낼 세금 계산 확인 (2027년 시행본 공포 뒤, 지금 `verified: false`)
- 거래 입력을 더 쉽게: 매달 같은 매수 반복 등록, 증권사 거래내역 파일 그대로 읽기
- 개인 데스크탑에서만 확인 가능: Docker 와 PostgreSQL 실행, DART 실제 키, 증권사 모의투자 연동
- 아직 확인 안 한 것: 실제 메일 발송, 실제 휴대폰 홈 화면 설치, ISA 손익 통산 법 조문

지금까지 한 일과 확인 결과는 [worklog.md](worklog.md), 제품화 상태와 공개 전 할 일은 [product-plan.md](product-plan.md), 다음 할 일 목록은 [roadmap.md](roadmap.md) 의 체크 안 된 항목.

## 2. 처음 한 번 설치 (Windows)

| 도구 | 버전 (확인한 값) | 설치 |
|---|---|---|
| Git | 2.5x | `winget install Git.Git` |
| Python | 3.12 | `winget install Python.Python.3.12` |
| uv | 0.13 이상 | `python -m pip install uv` |
| Node.js | 22 이상 (확인 26) | `winget install OpenJS.NodeJS` |
| Docker Desktop | 서버로 띄울 때만 | `winget install Docker.DockerDesktop` |

줄바꿈 설정 (Windows 에서 CRLF 가 섞이지 않게, 한 번만)

```powershell
git config --global core.autocrlf input
```

## 3. 코드 받기

```powershell
git clone https://github.com/yeonsoo98/laughtale.git
cd laughtale
copy .env.example .env    # 값 채우기 (아래 표)
```

`.env` 값 (git 에 올리지 않음, PC 마다 따로)

| 키 | 필요 | 설명 |
|---|---|---|
| LT_SECRET_KEY | 서버로 쓸 때 필수 | `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| LT_DB_PASSWORD | Docker 일 때 필수 | PostgreSQL 비밀번호 |
| LT_ALLOW_SIGNUP | 선택 | 본인만 쓰려면 false |
| LT_PUBLIC_URL, LT_SMTP_*, LT_MAIL_FROM | 공개할 때 | 이메일 확인, 비밀번호 찾기 메일. 비우면 개발 모드는 API 창에 메일 내용 출력 |
| LT_ENFORCE_PLANS | 선택 | true 면 유료 기능 제한. 공개 전까지 false |
| LT_DART_API_KEY | 선택 | 국내 재무 (opendart.fss.or.kr 무료). 없으면 Yahoo 재무 4년치 |
| LT_SEC_USER_AGENT | 선택 | SEC 요청자 표시. 비우면 기본값 |
| LT_ECOS_API_KEY | 선택 (권장) | 기준 환율(매매기준율), 국고채 금리. 없으면 Yahoo 환율 |
| LT_DATA_GO_KR_KEY | 선택 | KRX 금 시세 (금현물 계좌, 김치프리미엄) |
| LT_KIS_*, LT_TOSS_* | 선택 | 증권사 연동 |

개인 키, 실제 계좌번호는 개인 PC 의 `.env` 에만. 회사 노트북에는 두지 않음.

- 저장소를 비공개로 바꾼 뒤에는 이 명령에서 GitHub 로그인 창이 뜸. yeonsoo98 계정으로 로그인
- 받은 뒤 `git log --oneline -3` 으로 작업한 PC 와 최근 커밋이 같은지 확인. 다르면 다른 PC 에서 아직 push 하지 않은 것

## 4. 개발 모드로 실행 (Docker 없이, SQLite)

```powershell
cd backend
python -m uv sync                      # 의존성 (scikit-learn 포함)
python -m uv run laughtale create-user <아이디> --admin
cd ..\web
npm install
cd ..
.\scripts\dev.ps1                      # API :8000, 화면 :5173
```

- 브라우저: http://localhost:5173 , API 문서: http://localhost:8000/api/docs
- DB 는 `var/laughtale.db`. 서버가 시작할 때 Alembic 으로 최신 스키마까지 자동 업그레이드 (현재 0011, 0009 는 되돌리기 불가라 올리기 전 백업 권장)
- 위 명령이 `uv` 를 찾지 못한다고 하면 `python -m pip install uv` 를 먼저 실행
- 개발 모드는 `.env` 없이도 실행됨
- 처음 화면을 열면 시세, 재무를 외부에서 받아 캐시에 저장하느라 느림. 두 번째부터 빠름
- 관심 종목 화면의 추천 묶음으로 관심 종목 한 번에 등록 (미국 기술주, 국내 대형주 5, 비상장, 자산군 대표)

## 5. 테스트

```powershell
cd backend
python -m uv run ruff check src tests   # 린트
python -m uv run pytest                 # 오프라인 (외부 호출 없음, 116개)
python -m uv run pytest -m network      # 실제 외부 API (시세 provider 13개)
cd ..\web
npm run build                           # 타입 검사 + 빌드
npm run e2e                             # 실제 브라우저(Edge) 기능 테스트, 빌드 결과물과 임시 DB 사용 (개발 서버를 켜 둔 채로 가능), 인터넷 필요. 캡처는 web/e2e/out
```

커밋 전 확인: 문서, 화면 문구에 가운뎃점, 긴 대시 문자, 경어체 종결이 없는지 검색 (규칙은 [../CLAUDE.md](../CLAUDE.md))

## 6. 데이터 옮기기 (PC 사이)

코드는 git, 데이터(계정, 관심 종목, 계좌, 거래, 기록)는 백업 파일로. 두 PC 모두 먼저 `git pull` 로 같은 코드여야 함.

```powershell
# 데이터가 있는 PC (예전 DB 면 최신 구조로 올린 뒤 백업하므로 위 A 의 사본 명령 먼저)
cd backend
python -m uv run laughtale backup                  # 저장 위치가 화면에 표시됨, 기본 var/backups

# 옮겨 갈 PC (가입이나 create-user 를 하기 전, 빈 DB 에만)
cd backend
python -m uv run laughtale restore <백업 파일>
```

- 계정도 같이 옮겨짐 → 옮긴 뒤 원래 아이디와 비밀번호로 로그인
- 이미 계정을 만든 PC 라면 서버를 끄고 `var\laughtale.db*` 파일을 모두 다른 폴더로 옮긴 뒤 복원
- 양쪽 데이터를 합치는 기능은 없음. 한 PC 를 원본으로 정하고 사용
- 백업 파일에는 개인 자산 정보가 있음 → USB 나 개인 클라우드로만 옮기고 git, 회사 Drive 에 올리지 않음
- 시세 캐시는 빠져 있음 (다시 받으면 됨). 같이 옮기려면 `backup --prices`

## 7. 개인 데스크탑에 서버로 띄우기 (Docker)

```powershell
docker compose up -d --build
docker compose exec api laughtale create-user <아이디> --admin
```

- 접속 http://localhost:8080 , 밖에서는 Tailscale (`http://<데스크탑 이름>:8080`), 공유기 포트 개방 없음
- 매일 03:30 자동 백업 (`LT_BACKUP_DIR` 를 개인 클라우드 동기화 폴더로 지정 권장)
- Vercel 은 쓰지 않음 (백엔드, DB, 스케줄러가 계속 돌아야 함). 예전 블로그용 Vercel 프로젝트가 저장소에 연결돼 있으면 push 마다 실패 메일이 옴 → Vercel 에서 Git 연결 해제

## 8. 에이전트(Claude Code)로 이어서 개발

- 저장소 루트의 [CLAUDE.md](../CLAUDE.md) 를 먼저 읽음 (원칙, 실행 방법, 확장 위치, 문구 규칙)
- 설계는 [architecture.md](architecture.md), 할 일은 [roadmap.md](roadmap.md), 요약 화면 규칙은 [poneglyph.md](poneglyph.md)
- 요청 예시: "laughtale 로드맵에서 다음 할 일 진행해줘", "주도주 알고리즘 이렇게 넣어줘: ..."
- 확장 위치

| 추가할 것 | 위치 |
|---|---|
| 시세 출처 | `backend/src/laughtale/data/providers/` + `data/registry.py` |
| 재무 출처 | `data/fundamentals/` (AnnualReport 형식으로) + `data/fundamentals/service.py` 의 candidates |
| 쉬운 설명 글 | `web/src/pages/Learn.tsx` (세법 숫자는 `/public/numbers` 로 기준표에서) |
| 연봉 구간, 계좌 비교 | `modules/saving/plan.py` 의 board, 화면은 `components/RuleBoard.tsx` |
| 무료와 유료 기준, 가격 | `billing/plans.py` 의 FEATURES, 화면은 `components/PlanTable.tsx` |
| 넣었음 기록 | `modules/saving/progress.py`, 표 `saving_deposits`, 화면은 `components/MonthCard.tsx` |
| 매달 모았다면 자산 | `api/routers/saving.py` 의 OPTIONS, 화면은 `components/SavingSim.tsx` |
| 예측 모델 | `modules/forecast/models.py` 의 MODELS 에 한 줄 |
| 주도주 알고리즘 | `modules/leaders/` 에 Scorer 구현 후 SCORERS 에 등록 |
| 관심 종목 묶음 | `modules/watch/groups.py` |
| 세법 수치 | `modules/tax/rules/<연도>.yaml` |
| 화면 | `web/src/pages/`, 메뉴는 `web/src/App.tsx` 의 NAV |

## 9. 알려진 한계

- Yahoo(yfinance) 는 비공식 데이터. IP 차단이 오면 잠시 뒤 다시, 장기적으로 증권사 API 로
- 국내 ETF, 주식은 배당 재투자 미반영 (가격만), 결과 화면에 표시됨
- DART 재무는 실제 키로 아직 확인 안 함 (데스크탑에서 키 넣고 확인)
- DCF 는 가정에 매우 민감. 금융사, 적자 기업은 계산 안 하거나 경고
- 예측 검증 결과, 주요 지수에서 단순 기준선보다 나은 모델은 아직 없음 (화면이 그대로 보여 줌)

## 10. 화면 공통 기능 위치

| 기능 | 위치 |
|---|---|
| 종목 검색 한 칸 (한글 이름, 띄어쓰기 무시, 국내 6자리 코드, 영문 티커) | `web/src/components/AssetSearch.tsx`, 내장 한글 목록 `backend/src/laughtale/data/aliases.py` |
| 용어 풀이 (표 머리글, 입력 이름에 마우스) | `web/src/lib/glossary.ts` 에 추가하면 자동 |
| 금액 입력 (쉼표, 1,000만원 표시) | `web/src/components/AmountInput.tsx` |
| 마지막 입력 기억 (브라우저 저장) | `web/src/lib/persist.ts` usePersistentState |
| 시작하기 안내 (관심 종목, 계좌, 거래 순서) | 한눈에 보기 화면 위쪽, 다 하면 사라짐 |
| 분석 패널 (멀티플 근거, EV/EBITDA, 판단 기록) | `web/src/components/Analysis.tsx`, 계산 `modules/watch/multiples.py`, 채점 `modules/watch/notes.py` |
| 관심 종목 표, 적정주가 계산 | `web/src/pages/Watch.tsx`, `backend/src/laughtale/modules/watch/board.py`, API `api/routers/watch.py` |
| 휴대폰 화면 | `styles.css` 의 `@media (max-width: 820px)` |

- 내장 목록 (`data/aliases.py` 한글 이름, `modules/watch/groups.py` 추천 묶음) 은 사람이 적은 고정 목록이라 상장, 티커 변경이 생기면 직접 고침. 시세, 실적, 검색 결과는 매번 Yahoo 에서 새로 받음
- KRX 개별 종목 전체 목록(FinanceDataReader)은 현재 404 → 내장 목록 + DART 키가 있으면 DART 회사 목록으로 보완
