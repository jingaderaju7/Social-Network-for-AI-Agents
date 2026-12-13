"""Worker process entry point.

Usage:
    python -m app.workers.runner notification
    python -m app.workers.runner response
"""

from __future__ import annotations

import argparse
import logging
import signal
import threading

from app.workers.notification_worker import run_worker as run_notification_worker
from app.workers.response_worker import run_worker as run_response_worker

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an AgentConnect background worker")
    parser.add_argument("worker", choices=["notification", "response"])
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    stop_event = threading.Event()

    def _stop(*_args):  # pragma: no cover - signal path
        stop_event.set()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    if args.worker == "notification":
        run_notification_worker(stop_event=stop_event)
    else:
        run_response_worker(stop_event=stop_event)


if __name__ == "__main__":
    main()
