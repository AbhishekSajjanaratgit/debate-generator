from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ai_services.clients.groq_client import generate
from ai_services.exceptions import AIServiceError
from ai_services.prompts.topic_prompts import topic_prompt
from ai_services.validators import TopicSuggestions
from fact_checker.services.source_retriever import SearchUnavailable, find_sources


class Command(BaseCommand):
    help = "Makes one small real request to each Groq model and to Tavily. Uses a little quota."

    def handle(self, *args, **options):
        checks = {
            f"Groq {model}": lambda model=model: self.check_groq(model)
            for model in (settings.GROQ_MODEL, settings.GROQ_EXTRACTION_MODEL)
        }
        checks["Tavily"] = self.check_tavily

        failed = []
        for name, check in checks.items():
            try:
                self.stdout.write(f"OK      {name}: {check()}")
            except (AIServiceError, SearchUnavailable) as exc:
                self.stdout.write(f"FAILED  {name}: {getattr(exc, 'message', 'Search failed.')}")
                failed.append(name)
        if failed:
            raise CommandError("Read the log lines above for the reason.")

    def check_groq(self, model):
        prompt = topic_prompt("Education", 1, [])
        result = generate(prompt, TopicSuggestions, max_tokens=1000, model=model, wait=False)
        return f"suggested {len(result.topics)} topic(s)"

    def check_tavily(self):
        sources = find_sources("The Earth orbits the Sun")
        return f"found {len(sources)} usable source(s)"
