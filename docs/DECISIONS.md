# Engineering Decisions

## 1. `hindsight-client==0.4.0` & `groq==0.15.0` SDK Signature Differences
In `hindsight-client==0.4.0`, the async methods on `Hindsight` have the following actual signatures:
- `aretain(bank_id, content, timestamp=None, context=None, document_id=None, metadata=None, entities=None, tags=None) -> RetainResponse`
- `arecall(bank_id, query, types=None, max_tokens=4096, budget='mid', tags=None, tags_match='any') -> list[RecallResult]`
  - Unlike synchronous `recall()` (which returns `RecallResponse` with `.results`), `arecall()` returns `list[RecallResult]` directly.
  - Strict tag matching is passed via `tags_match="all_strict"`.
- `areflect(bank_id, query, budget='low', context=None, tags=None, tags_match='any') -> ReflectResponse`
  - `include_facts` is not a parameter on `areflect()` in `0.4.0`; instead `ReflectResponse.based_on` carries the underlying fact sources when available.
- `delete_document` is not a top-level method on `Hindsight` in `0.4.0`, so `HindsightMemoryStore.delete_document` calls `DELETE /v1/default/banks/{bank_id}/documents/{document_id}` via `httpx.AsyncClient` with retry/backoff.

In `groq==0.15.0`, `AsyncCompletions.create()` does not accept `reasoning_effort` as a top-level keyword argument, so `GroqLLMClient` passes `extra_body={"reasoning_effort": "low"}`.

## 2. SQLite as State & Audit Only
Candidate discovery in `services/impact.py` strictly uses `HindsightMemoryStore.recall` with `tags=["kind:promise", f"policy:{key}"]` and `tags_match="all_strict"`. SQLite `Promise` rows are only hydrated by `document_id` from the recalled hits—never scanned directly.

## 3. Background Impact Analysis
`POST /api/changes/{id}/analyze` returns `202 Accepted` and runs `impact.analyze` in FastAPI `BackgroundTasks` using a dedicated SQLAlchemy session bound to the same engine (`sessionmaker(bind=db.get_bind())`), keeping both production and test engines isolated and consistent. When `use_memory=False`, it returns `0` candidates immediately without overwriting Memory ON cases.

## 4. Demo Gate Keys
`VITE_APP_KEY` is bundled into the frontend JavaScript and sent as `X-App-Key`. As noted in `.env.example`, this is a lightweight demo gate and not a substitute for user authentication.
