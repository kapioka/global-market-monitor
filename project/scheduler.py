from __future__ import annotations

import logging
import time
from typing import Callable

import schedule


def run_scheduler(
    job: Callable[[], None],
    hour: int,
    minute: int,
    run_immediately: bool = False,
    sleep_seconds: int = 30,
) -> None:
    logger = logging.getLogger("market_monitor.scheduler")
    scheduler = schedule.Scheduler()

    def run_job() -> None:
        try:
            job()
        except Exception:
            # A failed invocation must return to schedule so it can advance next_run.
            logger.exception("Scheduled report failed; the next scheduled run remains active.")

    scheduler.every().day.at(f"{hour:02d}:{minute:02d}").do(run_job)
    if run_immediately:
        run_job()
    while True:
        scheduler.run_pending()
        time.sleep(sleep_seconds)
