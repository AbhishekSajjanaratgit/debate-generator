# debate_generator007

A web app and REST API that writes a FOR and AGAINST debate on any topic, lets the user choose the winner,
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
| `web` | The browser interface: one page, plain JavaScript and CSS, no build step |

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

- App: http://127.0.0.1:8000/
- API documentation: http://127.0.0.1:8000/api/docs/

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

## Check the real services

    python manage.py check_services

This makes one small request to each Groq model and to Tavily, using your keys and a little quota.

## Web files in production

Run `python manage.py collectstatic` and have the web server serve `staticfiles/` at `/static/`.

## Docker

Docker runs only PostgreSQL. The API and the worker run in Python on your own computer.
