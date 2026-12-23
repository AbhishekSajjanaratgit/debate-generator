# debate_generator007

A web app and REST API that writes a FOR and AGAINST debate on any topic, lets the user choose the
winner, and checks the main claims against real web sources.

**Stack:** Python, Django, Django REST Framework, PostgreSQL, Groq, Tavily, Swagger UI, plain
JavaScript and CSS.

## Contents

- [External services and API keys](#external-services-and-api-keys)
- [How fact-checking works](#how-fact-checking-works)
- [System design](#system-design)
- [Project structure](#project-structure)
- [Setup](#setup-windows-powershell)
- [Run](#run)
- [Environment variables](#environment-variables)
- [Tests](#tests)

## External services and API keys

The project uses two outside services, and each needs its own API key.

| Service | Used for | Key in `.env` | Where to get it |
| --- | --- | --- | --- |
| [Groq](https://console.groq.com) | LLM API: suggests topics, and writes, corrects and judges debates | `GROQ_API_KEY` | console.groq.com |
| [Tavily](https://app.tavily.com) | Web search API: finds sources for fact-checking | `TAVILY_API_KEY` | app.tavily.com |

**Never commit a real key.** Keys belong only in `.env`, which Git ignores. `.env.example` lists the
names with empty values. If a key is ever exposed, delete it in the service's console and create a
new one.

### LLM models

Groq is the only LLM provider. Both models are open-weight models that OpenAI released and Groq
hosts, so the project needs no OpenAI account or key.

| Setting | Model | Job |
| --- | --- | --- |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Topics, debates, corrections, comparing evidence, judging |
| `GROQ_EXTRACTION_MODEL` | `openai/gpt-oss-20b` | Finding claims in the debate text |

Every request asks for JSON that follows a fixed schema. Pydantic checks each reply before it is
used, and an unusable reply gets one new attempt.

### What is sent to each service

- **Groq** receives topics, debate text, claims and source excerpts.
- **Tavily** receives the text of each factual claim.
- Neither receives names, email addresses or passwords from user accounts.

## How fact-checking works

| Tool | Part it plays |
| --- | --- |
| Groq `gpt-oss-20b` | Lists up to 6 factual claims and 3 opinions per side |
| Tavily Search | Finds web pages about each factual claim |
| `trusted_domains.py` | Rates each website as tier 1, 2 or 3 |
| Groq `gpt-oss-120b` | Says whether each excerpt supports or contradicts the claim |
| Python rules in `claim_verifier.py` | Choose the final label |

The AI never supplies a link or the final label. Links come only from Tavily, and only tier 1 and
tier 2 sites count towards the label:

| Credible sources that support | Credible sources that contradict | Label |
| --- | --- | --- |
| 1 or more | 0 | VERIFIED |
| 0 | 1 or more | CONTRADICTED |
| 1 or more | 1 or more | DISPUTED |
| 0 | 0 | UNVERIFIED |

Statements of opinion are labelled OPINION and are not searched.

- **Tier 1:** government, universities, international bodies and peer-reviewed publishers.
- **Tier 2:** recognised research institutions and established news organisations.
- **Tier 3:** everything else. These are shown but never decide a label.

The fact-checker is never told which side the user wants to win.

**Limits:** it compares short excerpts, not whole pages, and can miss claims. Treat the labels as a
guide, not as proof.

## System design

One diagram covers the whole system: its parts, what each one does, and how a debate moves through
them. GitHub draws it automatically. In VS Code, install a Mermaid preview extension.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 340}}}%%
flowchart TB
    user(["<b>User</b>"])
    page["<b>Web page</b> (JavaScript, CSS)<br/>Sign in, choose a topic and winner,<br/>follow progress, read the result"]
    api["<b>API server</b> (Django REST Framework)<br/>accounts: sign-in with JWT<br/>topics: suggested and custom topics<br/>debates: queue, list, read, delete<br/>fact_checker: claims and sources"]
    db[("<b>PostgreSQL</b> (in Docker)<br/>Users, topics, debates, statements,<br/>claims, sources and the debate queue")]

    subgraph worker["Debate worker (background process)"]
        write["<b>1. Write the debate</b><br/>Both sides: opening, arguments,<br/>rebuttals, closing<br/><i>Groq</i>"]
        extract["<b>2. Find the claims</b><br/>Separate facts from opinions<br/><i>Groq</i>"]
        search["<b>3. Find sources</b><br/>Search the web for each fact<br/><i>Tavily</i>"]
        label["<b>4. Label each claim</b><br/>AI compares the excerpts,<br/>Python rules choose the label<br/><i>Groq and Python</i>"]
        choice{"Who did the<br/>user choose?"}
        judge["<b>5a. Judge</b><br/>AI picks the winner from the<br/>arguments and the labels<br/><i>Groq</i>"]
        fix["<b>5b. Correct the chosen side</b><br/>Rewrite false claims, check again,<br/>delete any that are still false<br/><i>Groq and Tavily</i>"]
        case{"Is a truthful<br/>case left?"}
        done(["<b>COMPLETED</b><br/>Winner and reason"])
        failed(["<b>FAILED</b><br/>No winner"])
    end

    subgraph services["Outside services"]
        direction TB
        groq["<b>Groq API</b> (LLM)<br/>gpt-oss-120b: suggest, write,<br/>compare, correct, judge<br/>gpt-oss-20b: find claims"]
        tavily["<b>Tavily API</b> (web search)<br/>Finds pages and excerpts"]
        groq ~~~ tavily
    end

    user <--> page
    page <-->|"JSON with a JWT,<br/>checks progress every 3 seconds"| api
    api <-->|"saves requests,<br/>reads results"| db
    api -.->|topic suggestions| services
    db -->|next queued debate| write
    write --> extract --> search --> label --> choice
    choice -->|AI_DECIDES| judge --> done
    choice -->|FOR or AGAINST| fix --> case
    case -->|Yes| done
    case -->|No| failed
    worker <-.->|prompts and searches| services
    worker ==>|"saves progress<br/>and results"| db

    classDef person fill:#0f3a57,color:#ffffff,stroke:#0f3a57
    classDef part fill:#1769b5,color:#ffffff,stroke:#1769b5
    classDef step fill:#d3e8fb,color:#0f3a57,stroke:#1769b5
    classDef store fill:#ffe3c7,color:#4a2500,stroke:#a34700
    classDef external fill:#e3e8ec,color:#1b2b36,stroke:#8696a3
    classDef good fill:#d5f0e6,color:#0b4636,stroke:#0b6b50
    classDef bad fill:#fbdde1,color:#6b1422,stroke:#a81f35
    class user person
    class page,api part
    class write,extract,search,label,choice,judge,fix,case step
    class db store
    class groq,tavily external
    class done good
    class failed bad
    style worker fill:none,stroke:#1769b5
    style services fill:none,stroke:#8696a3
```

Solid arrows show the path of a debate, and dotted arrows show calls to outside services.
Each step names the service it uses.

- **The API server never waits for a debate.** It saves the request as QUEUED, and the worker picks
  it up from the database.
- **FOR and AGAINST are the two debaters.** AI_DECIDES is not a third debater. It means the AI
  judges, and neither side is corrected.
- **A topic that can't be debated** ends as FAILED after step 1.
- **If the source search is unavailable,** the debate still finishes and is marked as not
  fact-checked.
- **A failed step is tried up to 3 times.** Short rate limits are waited out, and longer ones put
  the debate back in the queue.
- **If the worker stops,** the debate continues from its last saved stage once its 15-minute hold
  ends.
- **Sign-in uses two tokens.** The access token lasts 15 minutes. The refresh token lasts 7 days and
  works once. Signing out cancels it.
- **Each outside service has one file.** Only `ai_services/clients/groq_client.py` talks to Groq,
  and only `fact_checker/services/source_retriever.py` talks to Tavily.

## Project structure

| Folder | Purpose |
| --- | --- |
| `config` | Settings, URLs, shared error format |
| `accounts` | Registration, login, logout, profile |
| `topics` | Categories, AI suggestions, custom topics |
| `ai_services` | Groq client, prompts, response validation |
| `debates` | Debates, pipeline, background worker |
| `fact_checker` | Claims, sources, classification |
| `web` | The browser interface: one page, plain JavaScript and CSS, no build step |
| `tests` | Automated tests |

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
| `DJANGO_SETTINGS_MODULE` | Which settings file to use. `config.settings.local` on your computer |
| `SECRET_KEY` | Signs tokens. Generate a long random value |
| `ALLOWED_HOSTS` | Addresses the server answers to |
| `LOG_LEVEL` | How much is logged, such as `INFO` or `WARNING` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Docker uses these to create the database |
| `DATABASE_URL` | PostgreSQL address. Uses the same password as `POSTGRES_PASSWORD` |
| `GROQ_API_KEY` | Key for the Groq LLM API |
| `GROQ_MODEL` | Main model |
| `GROQ_EXTRACTION_MODEL` | Model that finds claims |
| `GROQ_REASONING_EFFORT` | `low`, `medium` or `high`. Leave empty if the model does not support it |
| `TAVILY_API_KEY` | Key for the Tavily Search API |

## Tests

    pytest

Tests use fake Groq and Tavily services, so they need no keys and cost nothing.

## Check the real services

    python manage.py check_services

This makes one small request to each Groq model and to Tavily, using your keys and a little quota.

## Docker

Docker runs only PostgreSQL. The API and the worker run in Python on your own computer.
