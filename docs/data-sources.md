# 데이터 출처

2026-12-15 이 PC에서 `uv run pytest -m network` 로 실제 호출 확인.

| 자산군 | provider | 예시 심볼 | 키 | 확인 | 비고 |
|---|---|---|---|---|---|
| 국내 주식, ETF | krx (FinanceDataReader) | 005930, 069500 | 일부 기능 KRX 계정 | 통과 | 2026-09 이후 KRX 익명 요청 제한, 막히면 LT_KRX_ID/PW |
| 금 (국내) | krx | 411060 (ACE KRX금현물) | | 통과 | KRX 금시장 시세 자체는 data.go.kr 금융위원회 일반상품시세 API (무료 키) |
| 분기 EPS, 예상 EPS | Yahoo Analysis (yfinance earnings_history, earnings_estimate) | AAPL, 005930.KS, 141080.KQ | 없음 | 통과 | 관심 종목 표 non-GAAP PER, 하루 캐시 (fundamental_snapshots, source yahoo_eps) |
| 과거 분기 EPS, 재무 (EBITDA, 부채, 현금, 주식 수), 업종, 성장률 예상 | Yahoo (get_earnings_dates, 분기, 연간 재무제표, info, growth_estimates) | AAPL | 없음 | 통과 | 과거 EPS 는 분할 반영, 소수 둘째 자리 반올림 → 4분기 합 0.4 달러 미만 구간은 제외. 5일 캐시 (source yahoo_hist) |
| 미국 주식, ETF | yahoo (yfinance) | SPY, QQQ | 없음 | 통과 | 비공식, IP 차단 잦음 → 캐시 필수, 장기적으로 증권사 API 를 주 출처로 |
| 채권 | yahoo | TLT, SHY | 없음 | 통과 | 채권 ETF 로 대체. 금리는 아래 fedboard, ecos |
| 금, 원자재 선물 | yahoo | GC=F, CL=F, SI=F, HG=F | 없음 | 통과 | |
| 환율 (보조) | yahoo | KRW=X | 없음 | 통과 | ECOS 키가 없을 때만. 기준은 아래 매매기준율 |
| 코인 | upbit | KRW-BTC | 없음 | 통과 | IP 당 초당 10회, 검색 지원 |
| 미국 국채 금리 | fedboard (연준 H.15) | UST2Y, UST10Y | 없음 | 통과 (2026-12-18) | FRED 대신. 1976년부터 일별 |
| 원/달러 매매기준율, 국고채 3년, 10년 | ecos (한국은행) | 731Y001/0000001, 817Y002/010200000, 817Y002/010210000 | 무료 키 | 시험 키로 응답 확인 (2026-12-17) | 기준 환율. 키 없으면 Yahoo 환율로 대신하고 화면에 표시 |
| KRX 금시장 금 (1g 가격) | datagokr (공공데이터포털 금융위원회 일반상품시세) | 1kg | 무료 키 | 모의 응답만 | 영업일 다음 날 13시 이후 갱신. 종목 코드, 이름은 키 받은 뒤 확인 (TODO) |
| 미국장 같은 시각 일봉 | yahoo `심볼@HHZ` | GC=F@00Z | 없음 | 통과 (2026-12-18) | 60분봉에서 그 UTC 시각 시작가로 만든 일봉, 약 720일. 김치프리미엄 금 비교용 |
| 오늘의 거시경제 헤드라인 | 연준 보도자료 RSS (`data/news.py`) | press_all.xml | 없음 | 통과 (2026-12-18) | 제목과 링크만. 정책브리핑 RSS 는 주소가 404 라 보류 (TODO) |
| 해외 코인 (김치프리미엄) | coinbase | BTC-USD, ETH-USD | 없음 | 통과 (2026-12-18) | 일봉이 UTC 0시 시작 = 업비트 일봉과 같은 구간 |
| 미국 재무제표 | sec (EDGAR companyfacts) | AAPL | 없음 (User-Agent 필수) | 통과 | 10-K 연간, 15년. 초당 10회 제한. us-gaap 만 (해외 기업 20-F 미지원) |
| 국내 재무제표 | dart (OpenDART) | 005930 | 무료 키 | 미확인 | 사업보고서 연결 우선. 키 받아 확인 필요 |
| 재무 대체 | yahoo (yfinance) | AAPL, 005930.KS | 없음 | 통과 | 최근 4년, 주식 수 값이 틀린 경우 있음 → 최신 발행 주식 수 우선 |

# 이용 조건 (2026-12-17 원문 확인)

유료 서비스로 공개하려면 상업 이용이 되는 출처여야 함. 지금은 개인용 출처를 쓰고 provider 를 바꿔 끼울 수 있게 둠 (공개 전 교체, product-plan 4번).

| 출처 | 상업 이용 | 근거 (원문) | 판단 |
|---|---|---|---|
| 업비트 Open API | 불가 | 2024-10-30 개정 제5조: 데이터를 "무단으로 사용, 복제, 배포, 변경하거나 영리목적으로 이용하는 것은 금지" (docs.upbit.com 약관 개정 안내) | 개인용. 공개 전 교체 |
| KRX Open API | 불가 | 약관 제6조 2항 비상업 목적만, 제11조 2항 제3자 제공 금지, 제10조 3항 "KRX 통계정보" 표시 (openapi.krx.co.kr) | 개인용. 공공데이터포털 금융위원회 API 로 교체 가능 |
| FRED | 불가 | Legal Terms 금지 행위: 저장, 캐시, 보관 금지, 상업 이용은 사전 서면 동의 (fred.stlouisfed.org/legal/terms) | 쓰지 않음. 연준 H.15 로 교체 (2026-12-18) |
| 바이낸스 데이터 | 불가 | Vision Dataset Terms 3, 4조: CC BY-NC-SA, 유료 구독 상품에 사용 금지 | 쓰지 않음 |
| Yahoo (yfinance) | 불가 | 비공식 경로 | 개인용 |
| 연준 이사회 (H.15, 보도자료 RSS, FOMC 일정) | 가능 | "Unless otherwise indicated, information on Board's website is in the public domain" (federalreserve.gov/disclaimer.htm). 출처 표시 요청 | 사용 |
| 한국은행 ECOS, 홈페이지 | 가능 | 저작권 보호방침: 공표한 공공데이터는 자유 이용, 출처 한국은행 표시, 가공 시 그 사실 표시 | 사용 |
| 공공데이터포털 금융위원회 시세 (일반상품, 주식, 증권상품, 지수, 채권) | 가능 (조건) | 이용허락범위: 공공누리 1유형(출처 표시) + 제3자 권리(저작권 표시, 동일조건 변경허락) | 사용. 출처와 한국거래소 표시. 동일조건 변경허락의 범위는 공개 전 확인 (TODO) |
| 수출입은행 환율 | 가능 | 공공데이터포털 이용허락범위 제한 없음 | 보조 |
| 미 재무부 Fiscal Data | 가능 | "available to copy, adapt, redistribute ... for non-commercial and commercial purposes" | 필요 시 |
| BLS (미국 CPI, 고용 일정) | 가능 | 공공 저작물 (bls.gov/bls/linksite.htm). 단 자동 수집은 403 으로 막힘 | 1년치 일정을 손으로 옮겨 적음 |
| NBER 경기 정점, 저점 날짜 | 사실 정보 | 날짜 표를 출처와 함께 고정값으로 보관 | USREC 대신 |
| 정책브리핑 (korea.kr) | 가능 (글만) | 공공누리 1유형 표시 자료의 글. 사진은 따로 허락 필요 | 제목과 링크만 |
| 연합뉴스 RSS | 불가 | "비상업적 블로그와 개인적인 용도로만", 상업 이용 금지 (yna.co.kr/rss) | 쓰지 않음 |
| Coinbase 시세 | 미확인 | 약관 페이지 403 | 개인용. 공개 시 CoinGecko 유료(상업 라이선스) 등 |
| 국제 금 가격 (LBMA) | 유료 | IBA 사용, 재배포 라이선스 필요 | 개발 중에는 Yahoo 금 선물 (GC=F) |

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
