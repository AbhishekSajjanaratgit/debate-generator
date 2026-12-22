# AI Debate Generator

A REST API that writes a FOR and AGAINST debate on any topic, lets the user choose the winner,
and checks the claims against real web sources.

**Stack:** Python, Django, Django REST Framework, PostgreSQL, Groq, Tavily, Swagger UI.

## Structure

| Folder | Purpose |
| --- | --- |
| `config` | Settings, URLs, shared error format |
| `accounts` | Registration, login, logout, profile |
| `topics` | Categories, AI suggestions, custom topics |
| `ai_services` | Groq client, prompts, response validation |
| `debates` | Debates, pipeline, background worker |
| `fact_checker` | Claims, sources, classification |

The API saves a debate as QUEUED. The worker generates it, checks both sides, then either corrects
the chosen winner's false claims or, for AI_DECIDES, judges the debate.

## Setup (Windows PowerShell)

    python -m venv venv
    venv\Scripts\Activate.ps1
    pip install -r requirements-dev.txt
    copy .env.example .env

Fill in `.env`, then:

    docker compose up -d --wait
    python manage.py migrate
    python manage.py createcachetable

## Run

Use two terminals, both with `venv` active:

    python manage.py runserver
    python manage.py run_debate_worker

API documentation: http://127.0.0.1:8000/api/docs/

## Environment variables

| Name | Purpose |
| --- | --- |
| `SECRET_KEY` | Signs tokens. Generate a long random value |
| `DATABASE_URL` | PostgreSQL address. Uses the same password as `POSTGRES_PASSWORD` |
| `GROQ_API_KEY` | Key from console.groq.com |
| `GROQ_MODEL` | Writes, compares and judges |
| `GROQ_EXTRACTION_MODEL` | Finds claims |
| `GROQ_REASONING_EFFORT` | `low`, `medium` or `high`. Leave empty if the model does not support it |
| `TAVILY_API_KEY` | Key from app.tavily.com |

## Tests

    pytest

Tests use fake Groq and Tavily services, so they need no keys and cost nothing.

## Deployment

Build the image once and run it twice: with its default command for the API, and with
`python manage.py run_debate_worker` for the worker. Run `migrate` and `createcachetable` first.
Production settings expect a reverse proxy that handles HTTPS and sets `X-Forwarded-Proto`.
