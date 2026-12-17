# Retract Architecture

## Overview
Retract separates **authoritative operational state** (SQLite via SQLAlchemy 2) from **semantic/temporal/decision memory** (Hindsight).

```
Support Chat ──► Reply (Groq LLM + Hindsight Recall)
                    │
                    ▼
             Promise Extractor (exact quote substring check)
                    │
                    ▼
      SQLite (Promise) + Hindsight (kind:promise)
                    │
Policy Change ──────┼──► Impact Analyzer (Hindsight recall -> SQLite hydrate -> Judge -> Rank -> Draft)
                    │
                    ▼
        Human Review (Approve / Edit / Reject / Simulated Send)
                    │
                    ▼
         Hindsight Retain (kind:decision) ──► Hindsight Reflect (next change suggestions)
```

## Components
- **API (`backend/app/routers/`)**: FastAPI routers under `/api`, protected by `X-App-Key` (or `X-Admin-Key` for `/admin/*`, open `/health`).
- **Memory (`backend/app/memory/`)**: `MemoryStore` protocol with `HindsightMemoryStore` (production, async SDK with 3 retries + backoff) and `FakeMemoryStore` (offline tests only).
- **LLM (`backend/app/llm/`)**: `GroqLLMClient` (`openai/gpt-oss-120b`, `reasoning_effort="low"`) with JSON mode, Pydantic validation, one repair retry, and 429 backoff.
- **Services (`backend/app/services/`)**: `chat`, `extractor`, `policy`, `impact`, `ranking`, `drafts`, `learning`.
- **Frontend (`frontend/src/`)**: React + Vite + TypeScript + Tailwind UI with Chat, Policy Changes, Cases, Memory Search, and Eval views.
