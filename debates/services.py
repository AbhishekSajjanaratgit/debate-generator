from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.exceptions import APIException

from .models import Debate


class DebateInProgress(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "You already have a debate in progress. Wait for it or delete it."
    default_code = "debate_in_progress"


def queue_debate(user, topic, preferred_winner, rounds):
    """Save the debate. The worker finds it by its QUEUED status."""
    try:
        with transaction.atomic():
            return Debate.objects.create(
                user=user, topic=topic, preferred_winner=preferred_winner, rounds=rounds
            )
    except IntegrityError as exc:
        if "one_active_debate_per_user" in str(exc):
            raise DebateInProgress from exc
        raise
