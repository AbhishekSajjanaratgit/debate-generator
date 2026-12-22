"""The only file that talks to Groq."""

import logging
import time
from functools import lru_cache

import groq
from django.conf import settings

from ai_services.exceptions import AIInvalidResponse, AIRateLimited, AIUnavailable

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
MAX_WAITS = 3
LONGEST_WAIT_SECONDS = 90
# Checked by Pydantic after the reply arrives, so Groq does not need to support them.
LOCAL_ONLY_KEYWORDS = {"title", "minLength", "maxLength", "minItems", "maxItems"}


@lru_cache
def get_client():
    return groq.Groq(api_key=settings.GROQ_API_KEY, timeout=90, max_retries=0)


def generate(prompt, response_model, *, max_tokens, model=None, check=None, wait=True):
    """Ask Groq for JSON and return it as a validated `response_model` object.

    `check` may raise ValueError to reject an answer that has the right shape but wrong content.
    `wait` lets background work sleep through short rate limits. Web requests pass False.
    """
    if not settings.GROQ_API_KEY:
        logger.error("GROQ_API_KEY is not set")
        raise AIUnavailable

    model = model or settings.GROQ_MODEL
    problem = AIUnavailable
    for _ in range(MAX_ATTEMPTS):
        try:
            content = _request_with_waits(prompt, response_model, model, max_tokens, wait)
            result = response_model.model_validate_json(content or "")
            if check:
                check(result)
            return result
        except ValueError as exc:
            logger.warning("Invalid %s from %s: %s", response_model.__name__, model, exc)
            problem = AIInvalidResponse
        except groq.BadRequestError as exc:
            # Groq answers 400 when the model fails to follow the JSON schema.
            logger.warning("Groq rejected %s: %s", response_model.__name__, exc)
            problem = AIInvalidResponse
        except (groq.APIConnectionError, groq.InternalServerError) as exc:
            logger.warning("Groq request failed: %s", exc)
            problem = AIUnavailable
        except groq.APIStatusError as exc:
            logger.error("Groq refused the request: %s", exc)
            raise AIUnavailable from exc
    raise problem


def _request_with_waits(prompt, response_model, model, max_tokens, wait):
    waits = 0
    while True:
        try:
            return _request(prompt, response_model, model, max_tokens)
        except groq.RateLimitError as exc:
            seconds = _retry_after(exc)
            waits += 1
            if not wait or waits > MAX_WAITS or seconds > LONGEST_WAIT_SECONDS:
                raise AIRateLimited(seconds) from exc
            logger.info("Groq rate limit reached, waiting %s seconds", seconds)
            time.sleep(seconds)


def _request(prompt, response_model, model, max_tokens):
    options = {}
    if settings.GROQ_REASONING_EFFORT:
        options["reasoning_effort"] = settings.GROQ_REASONING_EFFORT

    started = time.monotonic()
    completion = get_client().chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": prompt.system},
            {"role": "user", "content": prompt.user},
        ],
        max_completion_tokens=max_tokens,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": response_model.__name__,
                "strict": True,
                "schema": _strict_schema(response_model.model_json_schema()),
            },
        },
        **options,
    )
    logger.info(
        "Groq %s model=%s seconds=%.1f tokens=%s",
        response_model.__name__,
        model,
        time.monotonic() - started,
        completion.usage.total_tokens if completion.usage else "unknown",
    )
    return completion.choices[0].message.content


def _strict_schema(node):
    if isinstance(node, list):
        return [_strict_schema(item) for item in node]
    if isinstance(node, dict):
        # A dict value means a field that happens to be called "title", so keep it.
        return {
            key: _strict_schema(value)
            for key, value in node.items()
            if key not in LOCAL_ONLY_KEYWORDS or isinstance(value, dict)
        }
    return node


def _retry_after(exc):
    try:
        return max(1, int(float(exc.response.headers.get("retry-after", 60))) + 1)
    except ValueError:
        return 60
