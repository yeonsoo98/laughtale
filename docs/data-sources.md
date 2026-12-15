# 데이터 출처

2026-12-15 이 PC에서 `uv run pytest -m network` 로 실제 호출 확인.

| 자산군 | provider | 예시 심볼 | 키 | 확인 | 비고 |
|---|---|---|---|---|---|
| 국내 주식, ETF | krx (FinanceDataReader) | 005930, 069500 | 일부 기능 KRX 계정 | 통과 | 2026-09 이후 KRX 익명 요청 제한, 막히면 LT_KRX_ID/PW |
| 금 (국내) | krx | 411060 (ACE KRX금현물) | | 통과 | KRX 금시장 시세 자체는 data.go.kr 금융위원회 일반상품시세 API (무료 키) |
| 분기 EPS, 예상 EPS | Yahoo Analysis (yfinance earnings_history, earnings_estimate) | AAPL, 005930.KS, 141080.KQ | 없음 | 통과 | 관심 종목 표 non-GAAP PER, 하루 캐시 (fundamental_snapshots, source yahoo_eps) |
| 과거 분기 EPS, 재무 (EBITDA, 부채, 현금, 주식 수), 업종, 성장률 예상 | Yahoo (get_earnings_dates, 분기, 연간 재무제표, info, growth_estimates) | AAPL | 없음 | 통과 | 과거 EPS 는 분할 반영, 소수 둘째 자리 반올림 → 4분기 합 0.4 달러 미만 구간은 제외. 5일 캐시 (source yahoo_hist) |
| 미국 주식, ETF | yahoo (yfinance) | SPY, QQQ | 없음 | 통과 | 비공식, IP 차단 잦음 → 캐시 필수, 장기적으로 증권사 API 를 주 출처로 |
| 채권 | yahoo | TLT, SHY | 없음 | 통과 | 채권 ETF 로 대체. 금리 자체는 FRED |
| 금, 원자재 선물 | yahoo | GC=F, CL=F, SI=F, HG=F | 없음 | 통과 | |
| 환율 | yahoo | KRW=X | 없음 | 통과 | |
| 코인 | upbit | KRW-BTC | 없음 | 통과 | IP 당 초당 10회, 검색 지원 |
| 금리, 경제지표 | fred | DGS10 | 무료 키 | 미확인 | 키 발급 후 확인 |
| 한국 금리, 경제지표 | ECOS (한국은행) | | 무료 키 | 미구현 | |
| 미국 재무제표 | sec (EDGAR companyfacts) | AAPL | 없음 (User-Agent 필수) | 통과 | 10-K 연간, 15년. 초당 10회 제한. us-gaap 만 (해외 기업 20-F 미지원) |
| 국내 재무제표 | dart (OpenDART) | 005930 | 무료 키 | 미확인 | 사업보고서 연결 우선. 키 받아 확인 필요 |
| 재무 대체 | yahoo (yfinance) | AAPL, 005930.KS | 없음 | 통과 | 최근 4년, 주식 수 값이 틀린 경우 있음 → 최신 발행 주식 수 우선 |

# 증권사 API (계좌 연동)

| 증권사 | 비용 | 방식 | 국내 | 미국 | 모의투자 | 판단 |
|---|---|---|---|---|---|---|
| 토스증권 | 무료(추정) | REST + WebSocket, OAuth2 | O | O | 불명확 | 2026-08 정식 오픈. 허용 IP 등록 필수. 토스 계좌를 쓰면 1순위 |
| 한국투자 KIS | 무료 | REST + WebSocket | O | O (일본, 홍콩 등 포함) | O (국내, 해외) | 문서, 커뮤니티 가장 풍부. 모의투자로 먼저 개발하기 좋음 |
| 키움 REST | 무료 | REST + WebSocket | O | O (2026-07~) | 국내 O | 키움 계좌가 있으면 |
| LS증권 | 무료 | REST + WebSocket | O | 불명확 | O | |

결론
- 개발과 검증은 한국투자 모의투자로 시작 (계좌 없이 실험 가능 범위가 가장 넓음)
- 실제 보유 동기화는 실제로 쓰는 증권사 어댑터 (토스 계좌면 토스)
- 토스와 한국투자 모두 실제 키가 있어야 테스트 가능 → 개인 데스크탑에서 1단계에 진행
- 요청 한도 수치는 공식 문서 확인 후 설정값으로 (출처마다 다름)

출처: developers.tossinvest.com, apiportal.koreainvestment.com, docs.upbit.com, github.com/FinanceData/FinanceDataReader
