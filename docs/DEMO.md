# Retract 60-Second Demo Script

## Prerequisites
1. Backend and frontend running (`docker compose up` or local `uvicorn` + `npm run dev`).
2. Seeded database (`POST /api/admin/seed` with `X-Admin-Key`, or `python -m scripts.seed`).

## Walkthrough
1. **Policy Change: Move SAML SSO from Pro to Enterprise**
   - Open **Policy Changes** (`/changes`).
   - Select `sso-policy` (currently v1: *SAML SSO is included on Pro and Enterprise plans at no additional cost.*).
   - Enter new text: `SAML SSO is now available on Enterprise plans only; Pro plans require upgrading to Enterprise.`
   - Click **Publish Change**.

2. **Contrast Memory OFF vs Memory ON**
   - Toggle **Hindsight Memory: OFF** at the top of **Policy Changes**.
   - Click **Analyze (Memory OFF)** on the new change.
   - Observe the banner: `0 historical promise candidates were discovered` (and existing cases are untouched).
   - Toggle **Hindsight Memory: ON** and click **Analyze (Memory ON)**.
   - Once status becomes `done`, click **View Cases**.

3. **Review & Decide Two Cases (Retain Decisions)**
   - On **Cases** (`/cases`), inspect the risk-ranked list.
   - Select the top affected Pro customer, inspect the exact verbatim **quote** and **Source Promise** trace.
   - Edit the draft if desired, enter reviewer name and reason (e.g., `"High-value Pro account renewing soon — grandfather SAML SSO through next renewal."`), and click **Approve**, then **Simulated Send**.
   - Select a second affected case and **Approve** or **Reject** with a clear reason. Both decisions are retained in Hindsight as `kind:decision`.

4. **Publish a Second Change to Show Learned Suggestions**
   - Return to **Policy Changes** and publish a second change (e.g., `data-retention` from 180 days to 90 days on Pro) and run **Analyze (Memory ON)**.
   - Open **Cases** for the second change.
   - In the case detail panel, observe the **Learned Suggestion** card powered by `Hindsight Reflect`, displaying the suggested action (`grandfather` / `notify` / `offer`) along with the **Precedent Decisions** source trace from step 3.
