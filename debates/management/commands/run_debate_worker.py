import logging
import time

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections

from debates.worker import claim_next_debate, process

logger = logging.getLogger(__name__)

IDLE_SECONDS = 2


class Command(BaseCommand):
    help = "Generates and fact-checks queued debates until you press Ctrl+C."

    def handle(self, *args, **options):
        self.stdout.write("Worker started. Press Ctrl+C to stop.")
        try:
            while True:
                self.work_once()
        except KeyboardInterrupt:
            self.stdout.write("Worker stopped.")

    def work_once(self):
        close_old_connections()
        try:
            debate = claim_next_debate()
            if debate:
                process(debate)
                return
        except OperationalError as exc:
            logger.error("Database problem, trying again: %s", exc)
        time.sleep(IDLE_SECONDS)
