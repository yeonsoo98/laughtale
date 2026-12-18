"""자주 찾는 종목의 한글 이름 목록 (검색용). 외부 검색이 한글을 못 찾거나 KRX 목록이 막혔을 때 보완.

형식: (provider, symbol, 이름, 자산군, 별칭들). 별칭은 띄어쓰기 없이 비교.
"""

US = "yahoo"
KR = "krx"

ALIASES: list[tuple[str, str, str, str, tuple[str, ...]]] = [
    # 미국 대형 기술주, 인기 종목
    (US, "AAPL", "애플", "equity", ("apple",)), (US, "MSFT", "마이크로소프트", "equity", ("마소", "microsoft", "ms")),
    (US, "GOOGL", "알파벳 (구글)", "equity", ("구글", "google", "alphabet")), (US, "AMZN", "아마존", "equity", ("amazon",)),
    (US, "META", "메타 (페이스북)", "equity", ("페이스북", "facebook")), (US, "NVDA", "엔비디아", "equity", ("nvidia",)),
    (US, "TSLA", "테슬라", "equity", ("tesla",)), (US, "AVGO", "브로드컴", "equity", ("broadcom",)),
    (US, "AMD", "AMD", "equity", ("에이엠디",)), (US, "MU", "마이크론", "equity", ("micron",)),
    (US, "SNDK", "샌디스크", "equity", ("sandisk",)), (US, "PLTR", "팔란티어", "equity", ("palantir",)),
    (US, "NFLX", "넷플릭스", "equity", ("netflix",)), (US, "TSM", "TSMC", "equity", ("대만반도체",)),
    (US, "INTC", "인텔", "equity", ("intel",)), (US, "QCOM", "퀄컴", "equity", ()), (US, "ASML", "ASML", "equity", ()),
    (US, "ARM", "ARM 홀딩스", "equity", ("암홀딩스",)), (US, "SMCI", "슈퍼마이크로", "equity", ("supermicro",)),
    (US, "ORCL", "오라클", "equity", ("oracle",)), (US, "CRM", "세일즈포스", "equity", ()), (US, "ADBE", "어도비", "equity", ()),
    (US, "NOW", "서비스나우", "equity", ()), (US, "CRWD", "크라우드스트라이크", "equity", ("crowdstrike",)), (US, "SNOW", "스노우플레이크", "equity", ("snowflake",)),
    (US, "SHOP", "쇼피파이", "equity", ()), (US, "UBER", "우버", "equity", ("uber",)), (US, "ABNB", "에어비앤비", "equity", ()),
    (US, "COIN", "코인베이스", "equity", ("coinbase",)), (US, "HOOD", "로빈후드", "equity", ()), (US, "MSTR", "스트래티지 (마이크로스트래티지)", "equity", ("마이크로스트래티지",)),
    (US, "IONQ", "아이온큐", "equity", ("ionq",)), (US, "RGTI", "리게티 컴퓨팅", "equity", ()), (US, "RKLB", "로켓랩", "equity", ("rocketlab",)),
    (US, "SOFI", "소파이", "equity", ()), (US, "COST", "코스트코", "equity", ()), (US, "WMT", "월마트", "equity", ()),
    (US, "BRK-B", "버크셔 해서웨이", "equity", ("버크셔",)), (US, "JPM", "JP모건", "equity", ("제이피모건",)),
    (US, "V", "비자", "equity", ()), (US, "MA", "마스터카드", "equity", ()), (US, "LLY", "일라이 릴리", "equity", ("릴리", "elililly", "lilly")),
    (US, "NVO", "노보 노디스크", "equity", ()), (US, "UNH", "유나이티드헬스", "equity", ()), (US, "KO", "코카콜라", "equity", ("cocacola",)),
    (US, "MCD", "맥도날드", "equity", ()), (US, "DIS", "디즈니", "equity", ()), (US, "NKE", "나이키", "equity", ()),
    (US, "SBUX", "스타벅스", "equity", ("starbucks",)), (US, "XOM", "엑슨모빌", "equity", ()), (US, "CVX", "쉐브론", "equity", ()),
    (US, "BA", "보잉", "equity", ()), (US, "LMT", "록히드마틴", "equity", ()),
    # 2026 신규 상장 (앤트로픽 2026-11-19, 스페이스X 2026-06-12, 둘 다 나스닥)
    (US, "ANT", "앤트로픽", "equity", ("anthropic", "엔트로픽", "클로드")), (US, "SPCX", "스페이스X", "equity", ("spacex", "스페이스엑스", "spaceexploration")),
    (US, "XYZ", "블록 (스퀘어)", "equity", ("block", "스퀘어", "square", "sq")), (US, "ANET", "아리스타 네트웍스", "equity", ("아리스타", "arista")),
    (US, "CRSP", "크리스퍼 테라퓨틱스", "equity", ("crispr", "크리스퍼")), (US, "CEG", "컨스텔레이션 에너지", "equity", ("constellation",)),
    (US, "SMR", "뉴스케일 파워", "equity", ("nuscale", "nuscalepower", "뉴스케일")), (US, "FSLR", "퍼스트솔라", "equity", ("firstsolar",)),
    (US, "COHR", "코히런트", "equity", ("coherent",)), (US, "U", "유니티 소프트웨어", "equity", ("유니티", "unity")),
    (US, "VRT", "버티브", "equity", ("vertiv", "vertivholdings")), (US, "CGNX", "코그넥스", "equity", ("cognex",)),
    (US, "FLNC", "플루언스 에너지", "equity", ("fluence", "fluenceenergy")), (US, "D", "도미니언 에너지", "equity", ("도미니언", "dominion")),
    (US, "ISRG", "인튜이티브 서지컬", "equity", ("intuitivesurgical",)), (US, "INOD", "이노데이터", "equity", ("innodata",)),
    (US, "ZETA", "제타 글로벌", "equity", ("제타", "zeta")), (US, "ONDS", "온다스 홀딩스", "equity", ("온다스", "ondas")),
    (US, "PATH", "유아이패스", "equity", ("uipath",)), (US, "LUNR", "인튜이티브 머신스", "equity", ("intuitivemachines",)),
    (US, "TER", "테라다인", "equity", ("teradyne",)), (US, "PGY", "파가야", "equity", ("pagaya",)),
    (US, "HIMS", "힘스앤허스", "equity", ("hims", "힘스")), (US, "CRWV", "코어위브", "equity", ("coreweave",)),
    (US, "CBRS", "세레브라스", "equity", ("cerebras",)), (US, "PHUN", "펀웨어", "equity", ("phunware",)),
    (US, "APP", "앱러빈", "equity", ("applovin",)), (US, "QS", "퀀텀스케이프", "equity", ("quantumscape",)),
    (US, "INV", "인벤처 (Accelsius 모회사)", "equity", ("인벤처", "innventure")),
    # 미국 ETF
    (US, "SPY", "미국 S&P500 (SPY)", "etf", ("s&p500", "에스앤피", "snp")), (US, "VOO", "미국 S&P500 (VOO)", "etf", ("s&p500",)),
    (US, "QQQ", "나스닥100 (QQQ)", "etf", ("나스닥",)), (US, "QQQM", "나스닥100 (QQQM)", "etf", ("나스닥",)),
    (US, "DIA", "다우존스 (DIA)", "etf", ("다우",)), (US, "IWM", "러셀2000 (IWM)", "etf", ("러셀", "소형주")),
    (US, "VTI", "미국 전체 주식 (VTI)", "etf", ()), (US, "SCHD", "미국 배당 (SCHD)", "etf", ("배당", "슈드")),
    (US, "JEPI", "커버드콜 JEPI", "etf", ("배당",)), (US, "JEPQ", "나스닥 커버드콜 JEPQ", "etf", ("배당",)),
    (US, "SOXX", "미국 반도체 (SOXX)", "etf", ("반도체",)), (US, "SMH", "미국 반도체 (SMH)", "etf", ("반도체",)),
    (US, "TQQQ", "나스닥 3배 (TQQQ)", "etf", ("레버리지",)), (US, "SOXL", "반도체 3배 (SOXL)", "etf", ("레버리지",)),
    (US, "XLK", "미국 기술 섹터 (XLK)", "etf", ()), (US, "XLE", "미국 에너지 섹터 (XLE)", "etf", ()), (US, "XLF", "미국 금융 섹터 (XLF)", "etf", ()),
    (US, "ARKK", "아크 혁신 (ARKK)", "etf", ("캐시우드",)), (US, "EFA", "선진국 주식 (EFA)", "etf", ()), (US, "EEM", "신흥국 주식 (EEM)", "etf", ()),
    (US, "TLT", "미 장기국채 (TLT)", "etf", ("장기채", "국채", "채권")), (US, "IEF", "미 중기국채 (IEF)", "etf", ("중기채", "채권")),
    (US, "SHY", "미 단기국채 (SHY)", "etf", ("단기채", "채권")), (US, "BIL", "미 초단기국채 (BIL)", "etf", ("채권",)),
    (US, "AGG", "미국 종합채권 (AGG)", "etf", ("채권",)), (US, "BND", "미국 종합채권 (BND)", "etf", ("채권",)),
    (US, "TIP", "미 물가연동채 (TIP)", "etf", ("채권",)), (US, "GLD", "금 (GLD)", "etf", ("금", "gold")),
    (US, "IAU", "금 (IAU)", "etf", ("금",)), (US, "SLV", "은 (SLV)", "etf", ("은", "silver")), (US, "USO", "원유 (USO)", "etf", ("원유",)),
    (US, "DBC", "원자재 (DBC)", "etf", ("원자재",)), (US, "VNQ", "미국 리츠 (VNQ)", "etf", ("리츠", "부동산")),
    (US, "BTC-USD", "비트코인 (달러)", "crypto", ("비트코인", "btc")), (US, "ETH-USD", "이더리움 (달러)", "crypto", ("이더리움", "eth")),
    # 지수
    (US, "^GSPC", "S&P500 지수", "other", ("s&p500", "지수")), (US, "^IXIC", "나스닥 종합 지수", "other", ("나스닥", "지수")),
    (US, "^KS11", "코스피 지수", "other", ("코스피", "kospi", "지수")), (US, "^KQ11", "코스닥 지수", "other", ("코스닥", "kosdaq", "지수")),
    # 국내 시가총액 상위, 인기 종목
    (KR, "005930", "삼성전자", "equity", ("삼전",)), (KR, "005935", "삼성전자우", "equity", ()),
    (KR, "000660", "SK하이닉스", "equity", ("하이닉스", "하닉")), (KR, "373220", "LG에너지솔루션", "equity", ("엘지엔솔", "엔솔")),
    (KR, "207940", "삼성바이오로직스", "equity", ("삼바",)), (KR, "005380", "현대차", "equity", ("현대자동차",)),
    (KR, "000270", "기아", "equity", ()), (KR, "068270", "셀트리온", "equity", ()), (KR, "105560", "KB금융", "equity", ()),
    (KR, "055550", "신한지주", "equity", ()), (KR, "035420", "NAVER", "equity", ("네이버",)), (KR, "035720", "카카오", "equity", ()),
    (KR, "012450", "한화에어로스페이스", "equity", ("한화에어로",)), (KR, "329180", "HD현대중공업", "equity", ()),
    (KR, "009540", "HD한국조선해양", "equity", ()), (KR, "267260", "HD현대일렉트릭", "equity", ()), (KR, "042660", "한화오션", "equity", ()),
    (KR, "010140", "삼성중공업", "equity", ()), (KR, "034020", "두산에너빌리티", "equity", ()), (KR, "028260", "삼성물산", "equity", ()),
    (KR, "012330", "현대모비스", "equity", ()), (KR, "006400", "삼성SDI", "equity", ()), (KR, "009150", "삼성전기", "equity", ()),
    (KR, "018260", "삼성에스디에스", "equity", ("삼성sds",)), (KR, "032830", "삼성생명", "equity", ()), (KR, "000810", "삼성화재", "equity", ()),
    (KR, "086790", "하나금융지주", "equity", ()), (KR, "316140", "우리금융지주", "equity", ()), (KR, "138040", "메리츠금융지주", "equity", ()),
    (KR, "024110", "기업은행", "equity", ()), (KR, "323410", "카카오뱅크", "equity", ()), (KR, "015760", "한국전력", "equity", ("한전",)),
    (KR, "051910", "LG화학", "equity", ()), (KR, "066570", "LG전자", "equity", ()), (KR, "003550", "LG", "equity", ()),
    (KR, "096770", "SK이노베이션", "equity", ()), (KR, "034730", "SK", "equity", ()), (KR, "017670", "SK텔레콤", "equity", ()),
    (KR, "030200", "KT", "equity", ()), (KR, "033780", "KT&G", "equity", ()), (KR, "005490", "POSCO홀딩스", "equity", ("포스코",)),
    (KR, "003670", "포스코퓨처엠", "equity", ()), (KR, "010130", "고려아연", "equity", ()), (KR, "011200", "HMM", "equity", ()),
    (KR, "047810", "한국항공우주", "equity", ("kai",)), (KR, "064350", "현대로템", "equity", ()), (KR, "259960", "크래프톤", "equity", ()),
    (KR, "352820", "하이브", "equity", ()), (KR, "036570", "엔씨소프트", "equity", ()), (KR, "251270", "넷마블", "equity", ()),
    (KR, "000100", "유한양행", "equity", ()), (KR, "042700", "한미반도체", "equity", ()), (KR, "086520", "에코프로", "equity", ()),
    (KR, "247540", "에코프로비엠", "equity", ()), (KR, "196170", "알테오젠", "equity", ()), (KR, "028300", "HLB", "equity", ()),
    (KR, "277810", "레인보우로보틱스", "equity", ()), (KR, "141080", "리가켐바이오", "equity", ("레고켐", "레고켐바이오", "레고캠", "리가켐")), (KR, "454910", "두산로보틱스", "equity", ()), (KR, "058470", "리노공업", "equity", ()),
    (KR, "039030", "이오테크닉스", "equity", ()), (KR, "090430", "아모레퍼시픽", "equity", ()), (KR, "097950", "CJ제일제당", "equity", ()),
    # 국내 인기 ETF
    (KR, "069500", "KODEX 200", "etf", ("코스피200",)), (KR, "360750", "TIGER 미국S&P500", "etf", ("s&p500",)),
    (KR, "133690", "TIGER 미국나스닥100", "etf", ("나스닥",)), (KR, "411060", "ACE KRX금현물", "gold", ("금",)),
    ("datagokr", "1kg", "KRX 금현물 (1g)", "gold", ("금현물", "krx금", "금시장", "금")),
    (KR, "148070", "KOSEF 국고채10년", "etf", ("국채", "채권")),
]


def norm(s: str) -> str:
    return s.lower().replace(" ", "")
