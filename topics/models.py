from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Category(models.TextChoices):
    TECHNOLOGY = "TECHNOLOGY", "Technology"
    ARTIFICIAL_INTELLIGENCE = "ARTIFICIAL_INTELLIGENCE", "Artificial Intelligence"
    EDUCATION = "EDUCATION", "Education"
    POLITICS = "POLITICS", "Politics"
    ENVIRONMENT = "ENVIRONMENT", "Environment"
    HEALTHCARE = "HEALTHCARE", "Healthcare"
    SOCIETY = "SOCIETY", "Society"
    BUSINESS = "BUSINESS", "Business"
    SCIENCE = "SCIENCE", "Science"


class Origin(models.TextChoices):
    SUGGESTED = "SUGGESTED", "Suggested"
    CUSTOM = "CUSTOM", "Custom"


class Topic(models.Model):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="topics"
    )
    title = models.CharField(max_length=300)
    category = models.CharField(max_length=30, choices=Category, blank=True)
    origin = models.CharField(max_length=10, choices=Origin)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint("created_by", Lower("title"), name="unique_topic_per_user"),
        ]

    def __str__(self):
        return self.title
