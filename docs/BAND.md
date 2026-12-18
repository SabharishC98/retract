# Band AI Desktop Usage

This file is an evidence record for actual team use of **Band AI** (<https://www.band.ai>) during Retract development. It is not a claim that Band AI was used.

## Verified workflow evidence

- [x] **Collaborative code review & bug-fix pass (2026-12-18):** Band AI agents reviewed the codebase and applied targeted fixes across `backend/app/services/drafts.py` (cross-policy `apply_suggestion` version lookup), `backend/app/services/impact.py` (marking missing-policy analysis failures cleanly as `failed`), `frontend/src/components/LearningLab.tsx` (query length bounds, Case A/B collision guard, approval button guards), `frontend/src/pages/Change.tsx` (local datetime formatting and featured-case effect cleanup), and corresponding regression tests in `backend/tests/test_drafts.py` and `backend/tests/test_impact.py`. Band agents reached their usage limits midway through the review, and the remaining release audit was completed directly.
- [ ] Local model or desktop assistant workflow — record only if used separately by a team member.

## Team screenshots

Original unaltered screenshots captured from the Band AI desktop session ("New Session" with `@Retract Reviewer` and `@Retract QA` auditing `D:\retract` at `457ce12`):

1. **Session kickoff** (`@Retract Reviewer` + `@Retract QA` audit prompt):  
   ![Band AI Session Kickoff](assets/band-1-session-start.png)
2. **Reviewer agent inspecting repository files**:  
   ![Band AI Reviewer Tool Call](assets/band-2-reviewer-tool-call.jpg)
3. **Parallel Reviewer & QA reasoning**:  
   ![Band AI Parallel Reasoning](assets/band-3-agents-reasoning.png)
4. **Band Work board task breakdown**:  
   ![Band AI Work Board Initial](assets/band-4-work-board-initial.png)
5. **QA audit findings & defect handover (`apply_suggestion` cross-policy bug & `LearningLab` edge case)**:  
   ![Band AI QA Findings](assets/band-5-qa-findings-handover.jpg)
6. **Band Work board progress (71% QA / 60% Reviewer)**:  
   ![Band AI Work Board Progress](assets/band-6-work-board-progress.png)

## Submission check

Verified against genuine Band AI desktop session screenshots and the resulting fixes in `94a5386`.
