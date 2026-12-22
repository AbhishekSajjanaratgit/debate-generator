from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Side(models.TextChoices):
    FOR = "FOR", "For"
    AGAINST = "AGAINST", "Against"


class PreferredWinner(models.TextChoices):
    FOR = "FOR", "For"
    AGAINST = "AGAINST", "Against"
    AI_DECIDES = "AI_DECIDES", "AI decides"


class Status(models.TextChoices):
    QUEUED = "QUEUED", "Queued"
    GENERATING = "GENERATING", "Generating"
    FACT_CHECKING = "FACT_CHECKING", "Fact-checking"
    REVISING = "REVISING", "Revising"
    EVALUATING = "EVALUATING", "Evaluating"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"


ACTIVE_STATUSES = [
    Status.QUEUED,
    Status.GENERATING,
    Status.FACT_CHECKING,
    Status.REVISING,
    Status.EVALUATING,
]


class FactCheckStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    COMPLETED = "COMPLETED", "Completed"
    FAILED = "FAILED", "Failed"


class Debate(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="debates"
    )
    topic = models.ForeignKey("topics.Topic", on_delete=models.RESTRICT, related_name="debates")
    preferred_winner = models.CharField(max_length=10, choices=PreferredWinner)
    actual_winner = models.CharField(max_length=10, choices=Side, null=True)  # noqa: DJ001
    winner_reason = models.TextField(blank=True)
    rounds = models.PositiveSmallIntegerField(default=2)
    status = models.CharField(max_length=15, choices=Status, default=Status.QUEUED)
    fact_check_status = models.CharField(
        max_length=10, choices=FactCheckStatus, default=FactCheckStatus.PENDING
    )
    error_code = models.CharField(max_length=40, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "-created_at"], name="debate_user_newest"),
            models.Index(fields=["status", "next_attempt_at"], name="debate_queue"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(rounds__gte=1, rounds__lte=3), name="debate_rounds_1_to_3"
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(status__in=ACTIVE_STATUSES),
                name="one_active_debate_per_user",
            ),
        ]

    def __str__(self):
        return f"Debate {self.pk}"


class DebateStatement(models.Model):
    class Kind(models.TextChoices):
        OPENING = "OPENING", "Opening"
        ARGUMENT = "ARGUMENT", "Argument"
        REBUTTAL = "REBUTTAL", "Rebuttal"
        CLOSING = "CLOSING", "Closing"

    debate = models.ForeignKey(Debate, on_delete=models.CASCADE, related_name="statements")
    side = models.CharField(max_length=10, choices=Side)
    kind = models.CharField(max_length=10, choices=Kind)
    round = models.PositiveSmallIntegerField(default=1)
    sequence = models.PositiveSmallIntegerField()
    content = models.TextField()
    supporting_evidence = models.TextField(blank=True)
    revised = models.BooleanField(default=False)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["debate", "sequence"], name="unique_statement_sequence"
            ),
        ]

    def __str__(self):
        return f"{self.side} {self.kind} {self.round}"
