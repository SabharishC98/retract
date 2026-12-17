# Engineering Decisions

## 1. `hindsight-client==1.3.2` & `groq==0.15.0` SDK Signature Differences
In `hindsight-client==1.3.2`, the async methods on `Hindsight` have the following signatures:
- `aretain(bank_id, content, timestamp=None, context=None, document_id=None, metadata=None, entities=None, tags=None, ...) -> RetainResponse`
- `arecall(bank_id, query, types=None, max_tokens=4096, budget='mid', tags=None, tags_match='any', ...) -> RecallResponse`
  - Results are read from `resp.results`. Strict tag matching uses `tags_match="all_strict"`.
- `areflect(bank_id, query, budget='low', context=None, tags=None, tags_match='any', include_facts=False, ...) -> ReflectResponse`
  - We pass `include_facts=True` and read `resp.based_on.memories`, resolving any missing `document_id` via `recall` so sources never have empty IDs.
- Document deletion uses the SDK `client.documents.delete_document(bank_id=..., document_id=...)`.

In `groq==0.15.0`, `AsyncCompletions.create()` does not accept `reasoning_effort` as a top-level keyword argument, so `GroqLLMClient` passes `extra_body={"reasoning_effort": "low"}`.

## 2. SQLite as State & Audit Only
Candidate discovery in `services/impact.py` strictly uses `HindsightMemoryStore.recall` with `tags=["kind:promise", f"policy:{key}"]` and `tags_match="all_strict"`. SQLite `Promise` rows are only hydrated by `document_id` from the recalled hits—never scanned directly.

## 3. Background Impact Analysis
`POST /api/changes/{id}/analyze` returns `202 Accepted` and runs `impact.analyze` in FastAPI `BackgroundTasks` using a dedicated SQLAlchemy session bound to the same engine (`sessionmaker(bind=db.get_bind())`), keeping both production and test engines isolated and consistent. When `use_memory=False`, it returns `0` candidates immediately without overwriting Memory ON cases.

## 4. Demo Gate Keys
`VITE_APP_KEY` is bundled into the frontend JavaScript and sent as `X-App-Key`. As noted in `.env.example`, this is a lightweight demo gate and not a substitute for user authentication.

## 5. Live Hindsight Integration Verification
Verified against live Hindsight (`hindsight-client==1.3.2`) via `HINDSIGHT_LIVE_TEST=1 pytest`:
- `backend/tests/test_api.py::test_live_hindsight_smoke PASSED` (part of `28 passed in 29.97s`)
- Exercised `health()`, `retain()` (`kind:promise` and `kind:decision`), `recall()` (`tags_match="all_strict"`), `reflect()` (`include_facts=True` returning non-empty `sources` with non-empty `document_id`s), and `delete_document()` via `DocumentsApi`.
