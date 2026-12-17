# How Retract Uses Hindsight

Retract uses a single Hindsight memory bank (`HINDSIGHT_BANK_ID`) and enforces strict separation between SQLite (state/audit) and Hindsight (discovery/learning).

## Tagging & Document IDs
| Kind | `document_id` | Tags |
|---|---|---|
| Promise | `promise:{conversation_id}:{message_id}:{n}` | `kind:promise`, `customer:{id}`, `policy:{key}` |
| Policy | `policy:{key}:v{version}` | `kind:policy`, `policy:{key}` |
| Decision | `decision:{case_id}` | `kind:decision`, `customer:{id}`, `policy:{key}` |

Retaining an existing `document_id` replaces it, so new policy versions and new promises always receive distinct `document_id`s.

## Core Operations
1. **Retain (`aretain`)**: Stores extracted agent promises, policy versions, and human approval/rejection decisions with context and timestamps. If `retain` fails during promise capture, the SQLite transaction is rolled back.
2. **Recall (`arecall`)**:
   - In **Chat** (when Memory is ON): recalls `customer:{id}` history.
   - In **Impact Analysis**: discovers affected promise candidates using multiple recall queries (old policy text, new policy text, paraphrases) tagged `kind:promise` + `policy:{key}` with strict tag matching (`all_strict`), deduplicated by `document_id`. Candidate discovery never scans SQL `Promise` directly; SQLite only hydrates recalled `document_id`s.
3. **Reflect (`areflect`)**:
   - In **Case Review**: reflects over `kind:decision` with `include_facts=True` to suggest `grandfather`, `notify`, or `offer` based on past human decisions, surfacing the precedent sources in the UI.
4. **Memory OFF Mode**:
   - Chat sees only the current message.
   - Impact analysis returns 0 candidates with an explanation and does not overwrite Memory ON cases.
