"""정기 작업: 매일 장 마감 후 관심 종목 시세 캐시 갱신. `laughtale scheduler` 로 실행."""

import logging
from datetime import date, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler

from laughtale.data.prices import get_bars
from laughtale.db.base import SessionLocal, init_db

log = logging.getLogger(__name__)

# TODO(1단계): 사용자 보유 종목, 관심 종목 테이블에서 읽기
WATCHLIST = [
    ("krx", "005930"), ("krx", "069500"),       # 삼성전자, KODEX 200
    ("yahoo", "SPY"), ("yahoo", "QQQ"),
    ("yahoo", "GC=F"), ("yahoo", "CL=F"),       # 금, WTI 선물
    ("yahoo", "TLT"), ("yahoo", "KRW=X"),       # 미 장기채 ETF, 원달러
    ("upbit", "KRW-BTC"), ("upbit", "KRW-ETH"),
]


def refresh_prices() -> None:
    start = date.today() - timedelta(days=365 * 5)
    with SessionLocal() as db:
        for provider, symbol in WATCHLIST:
            try:
                n = len(get_bars(db, provider, symbol, start))
                log.info("refresh %s %s: %d bars", provider, symbol, n)
            except Exception:
                log.exception("refresh 실패 %s %s", provider, symbol)


def run() -> None:
    init_db()
    sched = BlockingScheduler(timezone="Asia/Seoul")
    sched.add_job(refresh_prices, "cron", day_of_week="mon-sat", hour=7, minute=0)  # 미국장 마감 후
    sched.add_job(refresh_prices, "cron", day_of_week="mon-fri", hour=16, minute=0)  # 국내장 마감 후
    log.info("scheduler 시작")
    sched.start()
