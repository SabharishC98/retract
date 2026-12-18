# Retract

**An agent that fixes what a company already told customers when a fact changes.**

Support chat → promises captured → policy changes → affected promises found through Hindsight → outreach drafts → human approve/edit/reject → decision retained → the next change handled better.

## The problem

When a SaaS policy changes (for example, moving SAML SSO from Pro to Enterprise), support teams rarely know which customers were already promised the old terms in earlier conversations. Retract records agent commitments verbatim, searches remembered promise evidence, ranks potential impact, drafts transparent remediation for human review, and retains human decisions so future changes can surface relevant precedent.

## Demo and deployment

- **Public live app:** [https://retract-seven.vercel.app/](https://retract-seven.vercel.app/) (Vercel frontend backed by Render API + Hindsight + Groq).
- **Local app:** [http://localhost:5173](http://localhost:5173) after starting the stack below.
- **Demo video:** Not present in this checkout yet. Add the team's actual recording before linking it here.
- **Screenshots:** No product screenshots are present in this checkout yet. Add unaltered screenshots captured from the running app before linking them here.
- The step-by-step script is in [docs/DEMO.md](docs/DEMO.md).

## Setup

Copy `.env.example` to `.env` and supply working Hindsight and Groq configuration (`HINDSIGHT_URL`, `HINDSIGHT_API_KEY`, `HINDSIGHT_BANK_ID`, `GROQ_API_KEY`, `ADMIN_KEY`, `APP_KEY`, `VITE_APP_KEY`). Do not commit secrets. On ephemeral hosting without a persistent disk (such as Render free tier), set `AUTO_SEED_DEMO=true` to safely initialize the synthetic demo dataset on startup only when the database is empty (never resets existing data).

### Docker Compose

```powershell
# Windows (PowerShell)
Copy-Item .env.example .env
docker compose up --build
```

```bash
# Linux / macOS
cp .env.example .env
docker compose up --build
```

The UI is served at `http://localhost:5173`; the API health check is at `http://localhost:8000/api/health`. SQLite persists inside the `retract_data` volume at `/app/data/retract.db`.

### Manual local setup (Windows PowerShell & Linux/macOS)

```powershell
# Backend (Windows PowerShell)
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

```bash
# Backend (Linux / macOS)
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

```bash
# Frontend (Windows / Linux / macOS)
cd frontend
npm ci
npm run build   # or: npm run dev
```

For backend regression tests (offline, using `FakeMemoryStore` and `FakeLLMClient`):

```bash
cd backend
python -m pytest -v
```

## How retrieval works

The impact analyzer performs **two Hindsight recall passes** and deduplicates hits by document ID:

1. The targeted pass runs five policy-focused query variants with both `kind:promise` and `policy:<changed-key>` tags.
2. The broader recovery pass runs the old and new policy text with only the `kind:promise` tag. Because these results can belong to other policy keys, a cross-policy hit must pass an LLM subject-relevance check before it can be judged or made into a case. An unrelated hit is skipped. A relevant but misfiled hit is compared against the changed policy's old version, not a same-numbered version from a different policy namespace.

Only recalled document IDs are hydrated from SQLite, and only live promises are considered. Customer tier is considered during verdict judging; risk-ranked drafts are created only for affected promises. Human review remains required.

### Why Hindsight (`retain`, `recall`, `reflect`) is essential

- **`retain`**: Stores immutable, tagged records for promises (`kind:promise`), policy versions (`kind:policy`), human review decisions (`kind:decision`), and sent corrections (`kind:correction`) without conflating them.
- **`recall`**: Discovers candidate promises semantically across paraphrases and misfiled policies (`budget="high"`), rather than relying on fragile SQL keyword scans.
- **`reflect`**: Synthesizes past human decisions (`kind:decision`) with cited `document_id` sources so later policy changes surface grounded remediation suggestions while keeping humans in control.

```python
# backend/app/memory/hindsight.py
await self._client.aretain(
    bank_id=self._bank_id,
    content=content,
    document_id=document_id,
    tags=tags,
    context=context,
    timestamp=timestamp,
)

resp = await self._client.arecall(
    bank_id=self._bank_id,
    query=query,
    tags=tags,
    tags_match="all_strict" if tags else "any",
    max_tokens=max_tokens,
    budget=budget,
)

resp = await self._client.areflect(
    bank_id=self._bank_id,
    query=query,
    tags=tags,
    include_facts=True,
)
```

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/HINDSIGHT.md](docs/HINDSIGHT.md), and [docs/DECISIONS.md](docs/DECISIONS.md) for more detail.

## Evaluation results

`backend/eval/dataset.json` currently contains **72 cases**. The live evaluation compares memory off, a local `all-MiniLM-L6-v2` cosine-search baseline (0.25 policy-key threshold; 0.35 broad-recall threshold), and Hindsight retrieval, with the same LLM judge applied to recalled cases. Run it from `backend/` with live Hindsight and Groq services:

```powershell
python -m eval.run_eval --runs 1
```

The runner writes `backend/eval/results.json`, including the learning curve at 0, 5, and 15 retained decisions on **6 held-out cases**. Results in the table below are from the **committed single live run (`--runs 1`)** against live Hindsight (`retract-eval` bank) and Groq (`openai/gpt-oss-120b`), limited to 1 run due to Groq's 100 RPD quota. Note: all dataset cases are **synthetic**, and `unsure` verdicts are reported separately rather than counted as `affected`.

Retrieval varied between runs. Observed retrieval recall across runs: Hindsight 87.5–100%, plain vector search 90–100%. In two earlier back-to-back retrieval checks, vector search scored 100% and Hindsight 95%. We do not claim Hindsight retrieves better on this synthetic dataset. The cause of the variation is not fully established. The learning test has only 6 held-out cases.

| Method | Retrieval recall | Precision | End-to-end recall | F1 | TP / FP / FN | Unsure |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| Memory off | 0.0% | 0.0% | 0.0% | 0.0% | 0 / 0 / 40 | 0 |
| Plain vector search | 100.0% | 92.5% | 92.5% | 92.5% | 37 / 3 / 3 | 3 |
| Hindsight | 100.0% | 92.5% | 92.5% | 92.5% | 37 / 3 / 3 | 3 |

**Learning curve** (suggestion accuracy via live Hindsight `reflect` on **6 held-out cases**):
- `0` retained decisions: **0.0%** (`0/6`)
- `5` retained decisions: **66.7%** (`4/6`)
- `15` retained decisions: **100.0%** (`6/6`)

## Architecture

```text
Support Chat ──► Reply (Groq + Hindsight recall)
                    │
                    ▼
          Promise extractor (exact quote validation)
                    │
                    ▼
      SQLite promise + Hindsight kind:promise record
                    │
Policy change ─► targeted + broad recall ─► subject check for cross-policy hits
                    │                         │
                    └── SQLite hydration ◄────┘
                              │
                    Judge → Rank → Draft
                              │
          Human review → Hindsight retain → reflect on later changes
```

## Feature freeze

Feature scope is frozen for this release. Further work should be limited to correctness/security fixes, reproducibility, evidence-backed documentation, and fixes for verified failures. Do not add new product capabilities or make unverified performance, deployment, demo-media, or third-party-tool claims.

## Limitations

- `POST /api/cases/{id}/send` is a **simulated send**. It records `status = "sent"` in SQLite, marks the promise `corrected`, and retains the correction in Hindsight; it does not transmit email.
- `VITE_APP_KEY` is embedded in the frontend bundle and is a demo gate, not production authentication.
- `hindsight-client==1.3.2` `areflect` uses `include_facts=True` and reads `resp.based_on.memories`, resolving a missing `document_id` via recall (see [docs/DECISIONS.md](docs/DECISIONS.md)).
- [docs/BAND.md](docs/BAND.md) records the verified Band AI collaborative code-review pass (which reached Band agent usage limits midway through the review) along with 6 original Band AI desktop screenshots in `docs/assets/`.
