# Retract

**An agent that fixes what a company already told customers when a fact changes.**

Support chat → promises captured → policy changes → affected customers found through Hindsight → outreach drafts → human approve/edit/reject → decision retained → next change handled better.

---

## The Problem
When a SaaS policy changes (e.g., moving SAML SSO from Pro to Enterprise), support teams rarely know which customers were already promised the old terms in past chats. Retract captures agent commitments verbatim, discovers affected promises via **Hindsight** (`recall`), ranks customers by deal value and renewal urgency, drafts transparent remediation messages, and learns from human decisions (`retain` + `reflect`) so future policy changes surface grounded precedent suggestions.

## 60-Second Demo
1. Start the stack (`docker compose up` or local backend + frontend) and seed the database (`POST /api/admin/seed` with `X-Admin-Key`).
2. In **Policy Changes**, publish a change to `sso-policy` moving SAML SSO from Pro to Enterprise.
3. Toggle **Hindsight Memory: OFF** and run **Analyze** → `0` candidates found.
4. Toggle **Hindsight Memory: ON** and run **Analyze** → affected Pro customers are discovered and ranked by risk score.
5. In **Cases**, review the exact quote, edit the draft, **Approve** with a reason, and trigger **Simulated Send**.
6. Publish a second change (`data-retention`) → **Cases** displays a **Learned Suggestion** (`grandfather` / `notify` / `offer`) backed by Hindsight `reflect` precedent sources.

See [docs/DEMO.md](docs/DEMO.md) for the full walkthrough.

## Setup
```bash
cp .env.example .env
# Fill in HINDSIGHT_URL, HINDSIGHT_API_KEY, HINDSIGHT_BANK_ID, GROQ_API_KEY
docker compose up --build
```

Or run locally:
```bash
# Backend
cd backend
python -m venv .venv && .venv/Scripts/activate  # or source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

## Architecture
```
Support Chat ──► Reply (Groq openai/gpt-oss-120b + Hindsight Recall)
                    │
                    ▼
             Promise Extractor (exact substring quote check)
                    │
                    ▼
      SQLite (Promise) + Hindsight (kind:promise)
                    │
Policy Change ──────┼──► Impact Analyzer (Hindsight recall ─► SQLite hydrate ─► Judge ─► Rank ─► Draft)
                    │
                    ▼
        Human Review (Approve / Edit / Reject / Simulated Send)
                    │
                    ▼
         Hindsight Retain (kind:decision) ──► Hindsight Reflect (next change suggestions)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/HINDSIGHT.md](docs/HINDSIGHT.md).

## Evaluation Results
Run `python -m eval.run_eval` inside `backend/` to benchmark:
1. `memory_off`
2. `plain_vector_search` (`sentence-transformers/all-MiniLM-L6-v2`)
3. `hindsight` (multi-query tag-filtered recall)

Offline benchmark run (`dataset.json`, 10 cases, `FakeMemoryStore` + deterministic judge fallback without live `HINDSIGHT_URL` / `GROQ_API_KEY`):

| Method | Precision | Recall | F1 | Avg Latency | TP / FP / FN |
|---|---:|---:|---:|---:|---:|
| `memory_off` | 0.0% | 0.0% | 0.0% | 0.00 ms | 0 / 0 / 7 |
| `plain_vector_search` | 100.0% | 100.0% | 100.0% | 22.59 ms | 7 / 0 / 0 |
| `hindsight` | 100.0% | 100.0% | 100.0% | 0.38 ms | 7 / 0 / 0 |

## Limitations
- `POST /api/cases/{id}/send` is a **simulated send** (records `status = "sent"` in SQLite without transmitting external email).
- `VITE_APP_KEY` is embedded in the frontend bundle and acts as a demo gate, not production authentication.
- `hindsight-client==0.4.0` `arecall` returns `list[RecallResult]` directly and `areflect` exposes `based_on` rather than an `include_facts` flag (documented in [docs/DECISIONS.md](docs/DECISIONS.md)).
