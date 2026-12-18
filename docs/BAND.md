# Band AI Desktop Usage

This file is an evidence record for actual team use of **Band AI** (<https://www.band.ai>) during Retract development. It is not a claim that Band AI was used.

## Verified workflow evidence

- [x] **Collaborative code review & bug-fix pass (2026-12-18):** Band AI agents reviewed the codebase and applied targeted fixes across `backend/app/services/drafts.py` (cross-policy `apply_suggestion` version lookup), `backend/app/services/impact.py` (marking missing-policy analysis failures cleanly as `failed`), `frontend/src/components/LearningLab.tsx` (query length bounds, Case A/B collision guard, approval button guards), `frontend/src/pages/Change.tsx` (local datetime formatting and featured-case effect cleanup), and corresponding regression tests in `backend/tests/test_drafts.py` and `backend/tests/test_impact.py`. Band agents reached their usage limits midway through the review, and the remaining release audit was completed directly.
- [ ] Local model or desktop assistant workflow — record only if used separately by a team member.

## Team screenshots

**Status: pending original screenshots from the team.** No Band AI screenshots were present in the reviewed checkout. Add original screenshots under `docs/assets/` and link them below only after the team supplies them. Do not create illustrative or reconstructed screenshots and describe them as real usage evidence.

- Screenshot 1: pending.
- Screenshot 2: pending.

## Submission check

Before submission, a team member who actually used Band AI should replace the pending notes with the verified workflow, date/context, and links to original screenshots. If the team did not use Band AI, state that plainly rather than implying otherwise.
