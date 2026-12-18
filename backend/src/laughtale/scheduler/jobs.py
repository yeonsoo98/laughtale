"""정기 작업. `laughtale scheduler` 로 실행.

- 시세: 장 마감 후 보유 종목(거래가 있는 종목), 관심 종목, 그 통화의 원화 환율을 미리 받아 둠
- 오늘의 거시경제: 화~토 07:30 카드 한 장 (DB macro_cards)
- 백업: 매일 새벽 DB 백업 (LT_BACKUP_DIR)
"""

import logging
from datetime import date, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import select

from laughtale.data.fx import fx_source
from laughtale.data.prices import get_bars
from laughtale.db.base import SessionLocal, init_db
from laughtale.db.models import Asset, Transaction, WatchItem

log = logging.getLogger(__name__)
MANUAL = "manual"
HISTORY_DAYS = 365 * 5


def targets(db) -> list[tuple[str, str]]:
    """갱신 대상 (provider, symbol). 수동 자산은 시세가 없어 제외."""
    ids = set(db.scalars(select(Transaction.asset_id).distinct())) | set(db.scalars(select(WatchItem.asset_id)))
    assets = list(db.scalars(select(Asset).where(Asset.id.in_(ids or [0]))))
    out = {(a.provider, a.symbol) for a in assets if a.provider != MANUAL}
    out |= {fx_source(a.currency) for a in assets if a.currency != "KRW"}
    return sorted(out)


def refresh_prices() -> None:
    start = date.today() - timedelta(days=HISTORY_DAYS)
    with SessionLocal() as db:
        todo = targets(db)
        log.info("시세 갱신 대상 %d개", len(todo))
        for provider, symbol in todo:
            try:
                n = len(get_bars(db, provider, symbol, start))
                log.info("refresh %s %s: %d bars", provider, symbol, n)
            except Exception:
                log.exception("refresh 실패 %s %s", provider, symbol)


def daily_backup() -> None:
    from laughtale.db.backup import backup

    try:
        log.info("백업 완료: %s", backup())
    except Exception:
        log.exception("백업 실패")


def macro_card() -> None:
    """오늘의 거시경제 카드 (미국장 마감 뒤 07:30)."""
    from laughtale.modules.macro.service import make_card
    try:
        with SessionLocal() as db:
            make_card(db, date.today(), refresh=True)
    except Exception:
        log.exception("오늘의 거시경제 카드 실패")


def run() -> None:
    init_db()
    sched = BlockingScheduler(timezone="Asia/Seoul")
    sched.add_job(refresh_prices, "cron", day_of_week="tue-sat", hour=7, minute=0)  # 미국장 마감 후
    sched.add_job(refresh_prices, "cron", day_of_week="mon-fri", hour=16, minute=0)  # 국내장 마감 후
    sched.add_job(macro_card, "cron", day_of_week="tue-sat", hour=7, minute=30)  # 시세 갱신 뒤
    sched.add_job(daily_backup, "cron", hour=3, minute=30)
    log.info("scheduler 시작")
    sched.start()
