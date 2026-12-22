from ai_services.clients.groq_client import generate
from ai_services.prompts.topic_prompts import topic_prompt
from ai_services.validators import TopicSuggestions


def suggest_topics(category, count, avoid):
    def check(result):
        if not result.topics:
            raise ValueError("No topics were returned")

    prompt = topic_prompt(category, count, avoid)
    # A person is waiting for this answer, so do not sleep through rate limits.
    result = generate(prompt, TopicSuggestions, max_tokens=1500, check=check, wait=False)
    return result.topics[:count]
