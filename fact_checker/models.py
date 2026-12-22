from django.db import models


class Classification(models.TextChoices):
    VERIFIED = "VERIFIED", "Verified"
    CONTRADICTED = "CONTRADICTED", "Contradicted"
    DISPUTED = "DISPUTED", "Disputed"
    UNVERIFIED = "UNVERIFIED", "Unverified"
    OPINION = "OPINION", "Opinion"


class Stance(models.TextChoices):
    SUPPORTS = "SUPPORTS", "Supports"
    CONTRADICTS = "CONTRADICTS", "Contradicts"
    NEUTRAL = "NEUTRAL", "Neutral"


class FactCheck(models.Model):
    statement = models.ForeignKey(
        "debates.DebateStatement", on_delete=models.CASCADE, related_name="fact_checks"
    )
    claim_text = models.TextField()
    quote = models.TextField()
    classification = models.CharField(max_length=12, choices=Classification)
    explanation = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.classification}: {self.claim_text[:50]}"


class Source(models.Model):
    fact_check = models.ForeignKey(FactCheck, on_delete=models.CASCADE, related_name="sources")
    title = models.CharField(max_length=500)
    url = models.URLField(max_length=1000)
    publisher = models.CharField(max_length=255)
    published_at = models.DateField(null=True)
    snippet = models.TextField()
    stance = models.CharField(max_length=11, choices=Stance)
    quality_tier = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["fact_check", "url"], name="unique_source_per_claim"),
        ]

    def __str__(self):
        return self.url
