import json
from pathlib import Path
from fastapi import APIRouter, Depends
from sqlalchemy import delete
from sqlalchemy.orm import Session
from app.deps import get_db, get_memory, require_admin_key, require_app_key
from app.errors import NotFoundError
from app.memory.base import MemoryStore
from app.models import Case, Change, Customer, Message, Policy, Promise
from app.services import learning

admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin_key)])
eval_router = APIRouter(prefix="/eval", tags=["eval"], dependencies=[Depends(require_app_key)])


@admin_router.post("/seed")
async def seed_endpoint(
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> dict:
    from scripts.seed import seed_all

    summary = await seed_all(db, memory)
    return {"status": "ok", **summary}


@admin_router.post("/reset")
async def reset_endpoint(
    db: Session = Depends(get_db),
    memory: MemoryStore = Depends(get_memory),
) -> dict:
    promises = db.query(Promise.document_id).all()
    policies = db.query(Policy.key, Policy.version).all()
    cases = db.query(Case.id).all()

    doc_ids = (
        [p[0] for p in promises]
        + [f"policy:{k}:v{v}" for k, v in policies]
        + [f"decision:{c[0]}" for c in cases]
        + [f"correction:{c[0]}" for c in cases]
    )
    for doc_id in doc_ids:
        try:
            await memory.delete_document(doc_id)
        except Exception:
            pass

    db.execute(delete(Case))
    db.execute(delete(Change))
    db.execute(delete(Promise))
    db.execute(delete(Message))
    db.execute(delete(Policy))
    db.execute(delete(Customer))
    db.commit()
    learning.invalidate_cache()
    return {"status": "reset", "deleted_documents": len(doc_ids)}


@eval_router.get("/results")
def get_eval_results() -> dict:
    results_path = Path(__file__).resolve().parents[2] / "eval" / "results.json"
    if not results_path.exists():
        raise NotFoundError("Evaluation results not found; run eval/run_eval.py first")
    return json.loads(results_path.read_text(encoding="utf-8"))
