# debate_generator007

A web app and REST API that writes a FOR and AGAINST debate on any topic, lets the user choose the
winner, and checks the main claims against real web sources.

**Stack:** Python, Django, Django REST Framework, PostgreSQL, Groq, Tavily, Swagger UI, plain
JavaScript and CSS.

## Contents

- [External services and API keys](#external-services-and-api-keys)
- [How fact-checking works](#how-fact-checking-works)
- [System design](#system-design)
- [Workflows](#workflows)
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

GitHub draws these diagrams automatically. In VS Code, install a Mermaid preview extension.

### System context diagram

Who uses the system, and what it depends on.

```mermaid
flowchart TB
    user(["<b>User</b><br/>Creates and reads debates"])
    dev(["<b>Developer</b><br/>Reads and tests the API"])
    app["<b>debate_generator007</b><br/>Writes debates and checks their claims"]
    groq["<b>Groq API</b><br/>Runs the language models"]
    tavily["<b>Tavily Search API</b><br/>Searches the web"]

    user -->|Uses in a browser| app
    dev -->|Uses Swagger UI| app
    app -->|Asks for text and judgements| groq
    app -->|Searches for sources| tavily

    classDef person fill:#0f3a57,color:#ffffff,stroke:#0f3a57
    classDef system fill:#1769b5,color:#ffffff,stroke:#1769b5
    classDef external fill:#e3e8ec,color:#1b2b36,stroke:#8696a3
    class user,dev person
    class app system
    class groq,tavily external
```

### C4 container diagram

The parts that run separately, and how they talk to each other.

```mermaid
flowchart TB
    user(["<b>User</b>"])

    subgraph system["debate_generator007"]
        page["<b>Web page</b><br/>JavaScript and CSS, in the browser<br/>Shows debates and their progress"]
        api["<b>API server</b><br/>Django REST Framework<br/>Signs users in, saves requests, returns results"]
        worker["<b>Debate worker</b><br/>Django management command<br/>Writes, checks and judges debates"]
        db[("<b>Database</b><br/>PostgreSQL 17 in Docker<br/>Stores data and the debate queue")]
    end

    groq["<b>Groq API</b>"]
    tavily["<b>Tavily Search API</b>"]

    user -->|Uses| page
    page -->|JSON over HTTP, with a JWT| api
    api -->|Reads and writes| db
    worker -->|Takes queued debates, saves results| db
    api -->|Topic suggestions only| groq
    worker -->|Prompts, HTTPS| groq
    worker -->|Searches, HTTPS| tavily

    classDef person fill:#0f3a57,color:#ffffff,stroke:#0f3a57
    classDef container fill:#1769b5,color:#ffffff,stroke:#1769b5
    classDef external fill:#e3e8ec,color:#1b2b36,stroke:#8696a3
    class user person
    class page,api,worker,db container
    style system fill:none,stroke:#1769b5
    class groq,tavily external
```

The API server never waits for a debate to be written. It saves the request, and the worker picks it
up from the database.

### Component diagram

The Django apps inside the API server and the worker.

```mermaid
flowchart TB
    page["Web page"]

    subgraph server["API server"]
        accounts["<b>accounts</b><br/>Register, login, logout, profile"]
        topics["<b>topics</b><br/>Categories, suggestions, custom topics"]
        debateviews["<b>debates</b> views and services<br/>Queue, list, read, delete"]
        factviews["<b>fact_checker</b> views<br/>Claims and sources"]
    end

    subgraph work["Debate worker"]
        runner["<b>debates/worker.py</b><br/>Takes a debate, retries failures"]
        pipeline["<b>debates/pipeline.py</b><br/>Runs the stages in order"]
        checker["<b>fact_checker/services</b><br/>Extract, search, compare, classify"]
    end

    subgraph shared["Shared code"]
        ai["<b>ai_services</b><br/>Prompts, Groq client, reply checks"]
    end

    db[("PostgreSQL")]
    groq["Groq API"]
    tavily["Tavily Search API"]

    page --> accounts & topics & debateviews & factviews
    accounts & topics & debateviews & factviews --> db
    runner --> pipeline
    runner --> db
    pipeline --> checker
    pipeline --> ai
    pipeline --> db
    checker --> ai
    checker --> tavily
    topics --> ai
    ai --> groq

    classDef component fill:#d3e8fb,color:#0f3a57,stroke:#1769b5
    classDef external fill:#e3e8ec,color:#1b2b36,stroke:#8696a3
    class accounts,topics,debateviews,factviews,runner,pipeline,checker,ai component
    class page,db,groq,tavily external
    style server fill:none,stroke:#8696a3
    style work fill:none,stroke:#8696a3
    style shared fill:none,stroke:#8696a3
```

Only `ai_services/clients/groq_client.py` talks to Groq, and only
`fact_checker/services/source_retriever.py` talks to Tavily.

### ER diagram

```mermaid
erDiagram
    USER ||--o{ TOPIC : saves
    USER ||--o{ DEBATE : creates
    TOPIC ||--o{ DEBATE : "is debated in"
    DEBATE ||--o{ DEBATE_STATEMENT : contains
    DEBATE_STATEMENT ||--o{ FACT_CHECK : "has claims"
    FACT_CHECK ||--o{ SOURCE : "is compared with"

    USER {
        bigint id PK
        varchar email UK "lowercase"
        varchar password "hashed"
        varchar name
        boolean is_active
        timestamp last_login
        timestamp date_joined
    }
    TOPIC {
        bigint id PK
        bigint created_by_id FK
        varchar title "unique per user"
        varchar category
        varchar origin "SUGGESTED or CUSTOM"
        timestamp created_at
    }
    DEBATE {
        bigint id PK
        bigint user_id FK
        bigint topic_id FK
        varchar preferred_winner "FOR, AGAINST or AI_DECIDES"
        varchar actual_winner "FOR, AGAINST or null"
        text winner_reason
        smallint rounds "1 to 3"
        varchar status
        varchar fact_check_status
        varchar error_code
        varchar model_name
        smallint attempts
        timestamp next_attempt_at
        timestamp created_at
        timestamp completed_at
    }
    DEBATE_STATEMENT {
        bigint id PK
        bigint debate_id FK
        varchar side "FOR or AGAINST"
        varchar kind "OPENING, ARGUMENT, REBUTTAL or CLOSING"
        smallint round
        smallint sequence "unique per debate"
        text content
        text supporting_evidence
        boolean revised
    }
    FACT_CHECK {
        bigint id PK
        bigint statement_id FK
        text claim_text
        text quote
        varchar classification
        text explanation
        timestamp created_at
    }
    SOURCE {
        bigint id PK
        bigint fact_check_id FK
        varchar title
        varchar url "unique per claim"
        varchar publisher
        date published_at
        text snippet
        varchar stance
        smallint quality_tier
    }
```

A user can have only one unfinished debate at a time. The login token tables, which belong to Simple
JWT, are left out.

### Sequence diagram

What happens when a user generates a debate.

```mermaid
sequenceDiagram
    actor User
    participant Page as Web page
    participant API as API server
    participant DB as PostgreSQL
    participant Worker
    participant Groq
    participant Tavily

    User->>Page: Enter a topic, choose the winner
    Page->>API: POST /topics/
    API->>DB: Save the topic
    API-->>Page: Topic id
    Page->>API: POST /debates/
    API->>DB: Save the debate as QUEUED
    API-->>Page: 202 Accepted

    par The page checks progress
        loop Every 3 seconds until finished
            Page->>API: GET /debates/{id}/
            API-->>Page: Status and statements so far
        end
    and The worker does the job
        Worker->>DB: Take the queued debate
        Worker->>Groq: Write the debate
        Groq-->>Worker: Statements for both sides
        Worker->>DB: Save the statements
        loop For each side
            Worker->>Groq: List the claims
            Worker->>Tavily: Search for each factual claim
            Tavily-->>Worker: Pages and excerpts
            Worker->>Groq: Compare claims with excerpts
        end
        Worker->>DB: Save claims, labels and sources
        alt The user chose FOR or AGAINST
            opt That side has contradicted claims
                Worker->>Groq: Rewrite the affected statements
                Worker->>Tavily: Search for sources again
                Worker->>Groq: Check the new text
            end
        else The user chose AI_DECIDES
            Worker->>Groq: Judge the debate
        end
        Worker->>DB: Save the result as COMPLETED
    end
    Page-->>User: Winner, transcript and sources
```

### Data flow diagram

Rounded boxes are processes, cylinders are stored data and square boxes are outside the system.
The user, Groq and Tavily appear more than once to avoid crossing lines.

```mermaid
flowchart TB
    user["User"]
    p1("1. Sign in")
    d1[("Users and tokens")]
    p2("2. Choose a topic")
    groq1["Groq"]
    d2[("Topics")]
    p3("3. Write the debate")
    groq2["Groq"]
    d3[("Debates and statements")]
    p4("4. Check the claims")
    web["Groq and Tavily"]
    d4[("Claims and sources")]
    p5("5. Correct or judge")
    groq3["Groq and Tavily"]
    p6("6. Show the result")
    reader["User"]

    user -->|email, password| p1
    p1 <-->|account, tokens| d1
    user -->|topic or category| p2
    p2 <-->|suggestions| groq1
    p2 -->|chosen topic| d2
    user -->|winner, rounds| p3
    d2 -->|topic| p3
    p3 <-->|prompt, debate| groq2
    p3 -->|statements| d3
    d3 -->|statements| p4
    p4 <-->|claims, excerpts, stances| web
    p4 -->|labels, links| d4
    d3 -->|statements| p5
    d4 -->|labels| p5
    p5 <-->|corrections, new checks, verdict| groq3
    p5 -->|final debate, winner| p6
    p6 -->|winner, transcript, sources| reader

    classDef process fill:#d3e8fb,color:#0f3a57,stroke:#1769b5
    classDef store fill:#ffe3c7,color:#4a2500,stroke:#a34700
    classDef external fill:#e3e8ec,color:#1b2b36,stroke:#8696a3
    class p1,p2,p3,p4,p5,p6 process
    class d1,d2,d3,d4 store
    class user,reader,groq1,groq2,groq3,web external
```

Corrected statements, their new labels and the winner are saved back to the same stores before they
are shown. Those return arrows are left out to keep the diagram readable.

## Workflows

### Choosing the winner

FOR and AGAINST are the two debaters. AI_DECIDES is not a third debater. It means the AI judges.

```mermaid
flowchart TD
    start(["User generates a debate"]) --> write["Write both sides"]
    write --> debatable{"Can the topic<br/>be debated?"}
    debatable -->|No| rejected(["FAILED: topic_rejected"])
    debatable -->|Yes| check["Fact-check both sides"]
    check --> who{"Who did the<br/>user choose?"}
    who -->|AI_DECIDES| judge["AI judges the arguments<br/>and the fact-check"]
    judge --> aiwin(["COMPLETED: the AI's winner"])
    who -->|FOR or AGAINST| false{"Does that side have<br/>contradicted claims?"}
    false -->|No| win(["COMPLETED: the chosen side wins"])
    false -->|Yes| fix["Rewrite them from the sources,<br/>then check again"]
    fix --> remove["Delete any sentence<br/>that is still false"]
    remove --> left{"Is there still an opening,<br/>an argument and a closing?"}
    left -->|Yes| win
    left -->|No| none(["FAILED: winner_not_supportable"])

    classDef good fill:#d5f0e6,color:#0b4636,stroke:#0b6b50
    classDef bad fill:#fbdde1,color:#6b1422,stroke:#a81f35
    class win,aiwin good
    class rejected,none bad
```

If the source search is unavailable, the debate still finishes and is marked as not fact-checked.

### Fact-checking one side

```mermaid
flowchart TD
    text["Statements from one side"] --> extract["Groq lists the claims"]
    extract --> kind{"Fact or<br/>opinion?"}
    kind -->|Opinion| opinion(["OPINION"])
    kind -->|Fact| search["Tavily searches the web"]
    search --> filter["Keep safe HTTPS links,<br/>best 3 by quality tier"]
    filter --> found{"Any sources?"}
    found -->|No| unverified(["UNVERIFIED"])
    found -->|Yes| compare["Groq compares the claim<br/>with each excerpt"]
    compare --> rules["Python rules count only<br/>tier 1 and tier 2 sites"]
    rules --> label(["VERIFIED, CONTRADICTED,<br/>DISPUTED or UNVERIFIED"])
```

### Debate status

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> GENERATING: worker takes it
    GENERATING --> FACT_CHECKING: debate saved
    FACT_CHECKING --> COMPLETED: nothing to correct
    FACT_CHECKING --> REVISING: chosen side has false claims
    FACT_CHECKING --> EVALUATING: AI_DECIDES
    REVISING --> COMPLETED
    EVALUATING --> COMPLETED
    GENERATING --> FAILED
    FACT_CHECKING --> FAILED
    REVISING --> FAILED
    EVALUATING --> FAILED
    COMPLETED --> [*]
    FAILED --> [*]
```

A failed step is tried up to 3 times. Short rate limits are waited out, and longer ones put the
debate back in the queue. If the worker stops, the debate continues from its last saved stage once
its 15-minute hold ends.

### Signing in

```mermaid
sequenceDiagram
    participant Page as Web page
    participant API as API server

    Page->>API: POST /auth/login/ with email and password
    API-->>Page: Access token (15 minutes) and refresh token (7 days)
    Page->>API: Request with the access token
    API-->>Page: Data
    Note over Page,API: The access token expires
    Page->>API: Request with the old token
    API-->>Page: 401
    Page->>API: POST /auth/refresh/ with the refresh token
    API-->>Page: New access and refresh tokens
    Page->>API: The same request again
    API-->>Page: Data
```

Each refresh token works once. Signing out cancels the current one.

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
