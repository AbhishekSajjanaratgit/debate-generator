"""Finds waiting debates and decides what to do when one goes wrong."""

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ai_services.exceptions import AIRateLimited, AIServiceError

from . import pipeline
from .models import ACTIVE_STATUSES, Debate, Status

logger = logging.getLogger(__name__)

RETRY_DELAY = timedelta(seconds=30)
LONGEST_QUEUE_TIME = timedelta(hours=1)


def claim_next_debate():
    """Reserve the next waiting debate. SKIP LOCKED stops two workers taking the same one."""
    now = timezone.now()
    with transaction.atomic():
        debate = (
            Debate.objects.select_for_update(skip_locked=True)
            .filter(status__in=ACTIVE_STATUSES, next_attempt_at__lte=now)
            .order_by("next_attempt_at")
            .first()
        )
        if debate:
            debate.attempts += 1
            debate.next_attempt_at = now + pipeline.LEASE
            debate.save(update_fields=["attempts", "next_attempt_at"])
    return debate


def process(debate):
    logger.info("Debate %s: attempt %s from %s", debate.pk, debate.attempts, debate.status)
    try:
        if debate.attempts > pipeline.MAX_ATTEMPTS:
            raise pipeline.PipelineFailure("too_many_attempts")
        pipeline.run(debate)
        logger.info("Debate %s: %s", debate.pk, debate.status)
    except pipeline.DebateLost:
        logger.info("Debate %s was deleted or taken over", debate.pk)
    except pipeline.PipelineFailure as exc:
        _fail(debate, exc.code)
    except AIRateLimited as exc:
        delay = timedelta(seconds=exc.retry_after)
        if timezone.now() + delay > debate.created_at + LONGEST_QUEUE_TIME:
            _fail(debate, exc.code)
        else:
            # Waiting for quota is not the debate's fault, so give the attempt back.
            _retry(debate, delay, attempts=debate.attempts - 1)
    except AIServiceError as exc:
        _retry_or_fail(debate, exc.code)
    except Exception:
        logger.exception("Debate %s crashed", debate.pk)
        _retry_or_fail(debate, "internal_error")


def _retry_or_fail(debate, code):
    if debate.attempts >= pipeline.MAX_ATTEMPTS:
        _fail(debate, code)
    else:
        _retry(debate, RETRY_DELAY)


def _retry(debate, delay, **changes):
    _update(debate, next_attempt_at=timezone.now() + delay, **changes)


def _fail(debate, code):
    logger.warning("Debate %s failed: %s", debate.pk, code)
    _update(
        debate,
        status=Status.FAILED,
        error_code=code,
        actual_winner=None,
        winner_reason="",
        completed_at=timezone.now(),
    )


def _update(debate, **changes):
    try:
        with transaction.atomic():
            pipeline.lock(debate)
            Debate.objects.filter(pk=debate.pk).update(**changes)
    except pipeline.DebateLost:
        logger.info("Debate %s was deleted or taken over", debate.pk)
