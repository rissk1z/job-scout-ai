# Job Scout AI

Two-stage AI job screener for junior/intern engineers: fetches fresh vacancies from the public **HeadHunter API**, filters out obvious mismatches with a deterministic prefilter to save LLM tokens, scores remaining roles via any **OpenAI-compatible LLM** (**DeepSeek**, OpenRouter, Groq, Ollama, OpenAI) with strict **Pydantic** validation, deduplicates via **SQLite (WAL)**, and delivers a structured digest with tailored cover-letter drafts to **Telegram** or **Markdown**.

---

## Architecture

```mermaid
flowchart LR
    HH["HeadHunter Public API<br/>(httpx async)"] --> DEDUP["SQLite WAL<br/>Deduplication"]
    DEDUP --> PRE["Stage 1: Rule-based Prefilter<br/>(saves LLM tokens)"]
    PRE -- "Rejected" --> DB1["Log rejection"]
    PRE -- "Passed" --> LLM["Stage 2: OpenAI-compatible LLM<br/>(DeepSeek / OpenRouter / Ollama)"]
    LLM --> PYD["Pydantic Validation<br/>+ Prompt-Injection Guard"]
    PYD --> DB2["SQLite WAL<br/>Store score & draft"]
    DB2 -- "score >= threshold" --> TG["Telegram Bot API<br/>/ Markdown Digest"]
```

### Engineering Highlights
- **Two-stage funnel for cost control:** obvious mismatches (e.g. `Senior`, `Lead`, `3+ years`) are dropped deterministically before spending a single LLM token.
- **Provider-agnostic LLM layer:** works out of the box with **DeepSeek (`deepseek-chat`)**, **OpenRouter**, **Groq**, **Ollama**, or **OpenAI** by changing 3 env vars (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`).
- **Structured output + guardrails:** LLM responses are parsed and strictly validated with **Pydantic** (`0..100` score, enum verdict, bounded bullet lists); raw vacancy text is isolated inside `<untrusted_vacancy_data>` tags to mitigate prompt injection.
- **Idempotent storage:** SQLite in `WAL` mode prevents re-scoring or sending duplicate alerts across runs.
- **Telegram delivery retry:** evaluated vacancies are saved before notification. If Telegram fails, the next scan retries eligible unsent alerts without another LLM call.
- **Offline demo mode & CI:** runs end-to-end with `--demo --dry-run` without API keys or network access, backed by `pytest` + GitHub Actions.

---

## Quick Start

### 1. Local setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Run instant offline demo (no API key needed)
```bash
job-scout scan --demo --mock-llm --dry-run
```

### 3. Configure DeepSeek (or any OpenAI-compatible provider)
```bash
cp .env.example .env
# Edit .env: set LLM_API_KEY (e.g. DeepSeek) and optionally TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
```

Run a real scan on HeadHunter:
```bash
job-scout scan --output reports/latest.md
```

Check screening stats & top matches:
```bash
job-scout stats
```

### 4. Docker
```bash
docker compose run --rm job-scout
```

---

The [sample report](examples/demo-report.md) shows the output using built-in fictional vacancies and a deterministic mock scorer. Its score labels are demo values, not results from an LLM or real employers.

## Tests

```bash
pytest -v
```
