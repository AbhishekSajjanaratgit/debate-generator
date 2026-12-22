from ai_services.services.topic_generator import suggest_topics

from .models import Category, Origin, Topic

AVOID_LIMIT = 30


def save_topic(user, title, category, origin):
    """Return (topic, created). The same title in another letter case is the same topic."""
    return Topic.objects.get_or_create(
        created_by=user,
        title__iexact=title,
        defaults={"title": title, "category": category, "origin": origin},
    )


def create_suggestions(user, category, count):
    recent = Topic.objects.filter(created_by=user, category=category).order_by("-id")
    avoid = list(recent.values_list("title", flat=True)[:AVOID_LIMIT])

    topics = []
    for title in suggest_topics(Category(category).label, count, avoid):
        topic, _ = save_topic(user, title[:300], category, Origin.SUGGESTED)
        if topic not in topics:
            topics.append(topic)
    return topics
