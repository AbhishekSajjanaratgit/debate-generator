from .base import *  # noqa: F403

# A fast hasher keeps tests quick. Never use it outside tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
GROQ_API_KEY = "test"
GROQ_MODEL = "main-model"
GROQ_EXTRACTION_MODEL = "extraction-model"
TAVILY_API_KEY = "test"