import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Loader2, RefreshCw, Sparkles, XCircle } from "lucide-react";
import { api } from "../api";
import { SourceTrace } from "./SourceTrace";
import type { CaseDetail, CaseListItem, ChangeRecord, Hit } from "../types";

export function LearningLab() {
  const [changes, setChanges] = useState<ChangeRecord[]>([]);
  const [selectedChangeId, setSelectedChangeId] = useState<number | null>(null);
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [caseAId, setCaseAId] = useState<number | null>(null);
  const [caseBId, setCaseBId] = useState<number | null>(null);

  const [beforeDetail, setBeforeDetail] = useState<CaseDetail | null>(null);
  const [afterDetail, setAfterDetail] = useState<CaseDetail | null>(null);
  const [recalledDecisions, setRecalledDecisions] = useState<Hit[]>([]);

  const [actor, setActor] = useState<string>("VP Support");
  const [reason, setReason] = useState<string>(
    "Grandfather annual Pro account to preserve renewal trust."
  );
  const [decisionSaved, setDecisionSaved] = useState<string | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [runningStep, setRunningStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listChanges()
      .then((chs) => {
        const done = chs.filter((c) => c.status === "done");
        setChanges(done);
        if (done.length > 0) {
          setSelectedChangeId(done[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load changes"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedChangeId) {
      setCases([]);
      return;
    }
    setLoading(true);
    setBeforeDetail(null);
    setAfterDetail(null);
    setRecalledDecisions([]);
    setDecisionSaved(null);
    api
      .listChangeCases(selectedChangeId)
      .then((list) => {
        const affected = list.filter((c) => c.verdict === "affected");
        const pool = affected.length >= 2 ? affected : list;
        setCases(pool);
        const openCases = pool.filter((c) => c.status === "open");
        const first = openCases[0] ?? pool[0] ?? null;
        const second = pool.find((c) => c.id !== first?.id) ?? null;
        setCaseAId(first?.id ?? null);
        setCaseBId(second?.id ?? null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load cases"))
      .finally(() => setLoading(false));
  }, [selectedChangeId]);

  const caseA = cases.find((c) => c.id === caseAId) ?? null;
  const caseB = cases.find((c) => c.id === caseBId) ?? null;

  async function handleCaptureBaseline() {
    if (!caseB) return;
    setRunningStep("baseline");
    setError(null);
    setAfterDetail(null);
    try {
      const [detail, mem] = await Promise.all([
        api.getCase(caseB.id),
        api.searchMemory(caseB.claim.slice(0, 500), "decision"),
      ]);
      setBeforeDetail(detail);
      setRecalledDecisions(mem.hits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to query baseline reflection");
    } finally {
      setRunningStep(null);
    }
  }

  async function handleRetainDecision(action: "approve" | "reject") {
    if (!caseA || !actor.trim() || !reason.trim()) return;
    if (caseA.status !== "open") {
      setError(`Case #${caseA.id} is already '${caseA.status}'. Pick an 'open' case for Case A.`);
      return;
    }
    setRunningStep("retain");
    setError(null);
    try {
      await api.decideCase(caseA.id, {
        action,
        reason: reason.trim(),
        actor: actor.trim(),
      });
      setDecisionSaved(`Retained decision:${caseA.id} (${action.toUpperCase()}) in Hindsight`);
      const mem = await api.searchMemory(caseA.claim.slice(0, 500), "decision");
      setRecalledDecisions(mem.hits);
      if (selectedChangeId) {
        const refreshed = await api.listChangeCases(selectedChangeId);
        const affected = refreshed.filter((c) => c.verdict === "affected");
        setCases(affected.length >= 2 ? affected : refreshed);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to retain decision");
    } finally {
      setRunningStep(null);
    }
  }

  async function handleReflectAfter() {
    if (!caseB) return;
    setRunningStep("reflect");
    setError(null);
    try {
      const [detail, mem] = await Promise.all([
        api.getCase(caseB.id),
        api.searchMemory(caseB.claim.slice(0, 500), "decision"),
      ]);
      setAfterDetail(detail);
      setRecalledDecisions(mem.hits);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run post-retention reflect");
    } finally {
      setRunningStep(null);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-slate-300 bg-white p-6 text-sm text-slate-600 shadow-sm">
        <Loader2 className="h-4 w-4 animate-spin text-navy" /> Loading analyzed cases for Learning Lab...
      </div>
    );
  }

  if (changes.length === 0 || cases.length < 2) {
    return (
      <div className="rounded-xl border border-slate-300 bg-white p-6 text-sm text-slate-600 shadow-sm">
        At least one analyzed policy change with 2+ cases is required to run the live Memory Learning Lab.
        Go to <span className="font-semibold text-navy">Policy Changes</span> to publish and analyze a change first.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-sm border border-gold/50 bg-[#fcfaf6] p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="font-mono text-[10px] uppercase tracking-widest text-gold">
              Live Hindsight Retain → Recall → Reflect
            </div>
            <h3 className="font-serif text-lg font-bold text-navy">Memory Learning Lab</h3>
            <p className="text-xs text-slate-600">
              Compare Hindsight&apos;s live recommendation on Case B before and after retaining a real human decision on comparable Case A.
            </p>
          </div>
          <select
            aria-label="Select analyzed change"
            value={selectedChangeId ?? ""}
            onChange={(e) => setSelectedChangeId(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-navy focus:border-navy focus:outline-none"
          >
            {changes.map((ch) => (
              <option key={ch.id} value={ch.id}>
                Change #{ch.id} · {ch.policy_key} (v{ch.old_version} → v{ch.new_version})
              </option>
            ))}
          </select>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          <div>
            <label htmlFor="lab-case-a" className="mb-1 block font-mono text-[10px] uppercase tracking-wider text-slate-500">
              Case A (Human Decision to Retain)
            </label>
            <select
              id="lab-case-a"
              value={caseAId ?? ""}
              onChange={(e) => {
                const nextA = Number(e.target.value);
                setCaseAId(nextA);
                setDecisionSaved(null);
                if (nextA === caseBId) {
                  const fallbackB = cases.find((c) => c.id !== nextA)?.id ?? null;
                  setCaseBId(fallbackB);
                  setBeforeDetail(null);
                  setAfterDetail(null);
                }
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-navy focus:outline-none"
            >
              {cases.map((c) => (
                <option key={c.id} value={c.id}>
                  #{c.id} · {c.customer_name} ({c.customer_plan}, ${c.deal_value.toLocaleString()}) [{c.status}]
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="lab-case-b" className="mb-1 block font-mono text-[10px] uppercase tracking-wider text-slate-500">
              Case B (Comparable Subsequent Case)
            </label>
            <select
              id="lab-case-b"
              value={caseBId ?? ""}
              onChange={(e) => {
                setCaseBId(Number(e.target.value));
                setBeforeDetail(null);
                setAfterDetail(null);
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-navy focus:outline-none"
            >
              {cases
                .filter((c) => c.id !== caseAId)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    #{c.id} · {c.customer_name} ({c.customer_plan}, ${c.deal_value.toLocaleString()}) [{c.status}]
                  </option>
                ))}
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-800">{error}</div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Step 1 */}
        <div className="space-y-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
          <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-slate-500">
            Step 1 · Baseline Reflect (Case B)
          </div>
          <p className="text-xs text-slate-600">
            Query Hindsight <code className="text-navy">reflect</code> on Case B before retaining Case A&apos;s decision.
          </p>
          <button
            type="button"
            disabled={!caseB || runningStep !== null}
            onClick={() => void handleCaptureBaseline()}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-navy px-3 py-2 text-xs font-semibold text-white hover:bg-navy/90 disabled:opacity-40"
          >
            {runningStep === "baseline" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin text-gold" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5 text-gold" />
            )}
            Inspect Case B Baseline
          </button>

          {beforeDetail && (
            <div className="rounded-lg border border-slate-200 bg-sand/40 p-3 text-xs">
              <div className="font-semibold text-navy">
                Initial Suggestion:{" "}
                {beforeDetail.suggestion ? beforeDetail.suggestion.action.toUpperCase() : "None (no precedent)"}
              </div>
              {beforeDetail.suggestion && (
                <>
                  <p className="mt-1 text-slate-700">{beforeDetail.suggestion.rationale}</p>
                  <div className="mt-1 font-mono text-[10px] text-slate-500">
                    Sources: {beforeDetail.suggestion.sources.map((s) => s.document_id).join(", ") || "none"}
                  </div>
                </>
              )}
            </div>
          )}
        </div>

        {/* Step 2 */}
        <div className="space-y-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
          <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-slate-500">
            Step 2 · Human Review &amp; Retain (Case A)
          </div>
          {caseA && (
            <div className="rounded border border-gold/40 bg-sand/30 p-2 text-[11px] text-slate-700">
              <span className="font-semibold text-navy">{caseA.customer_name}</span>: &ldquo;{caseA.quote}&rdquo;
            </div>
          )}
          <input
            type="text"
            aria-label="Reviewer name"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
            placeholder="Reviewer name"
            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-navy focus:outline-none"
          />
          <textarea
            rows={2}
            aria-label="Decision reasoning"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Genuine human review reasoning"
            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-navy focus:outline-none"
          />
          <div className="flex gap-2">
            <button
              type="button"
              disabled={
                !caseA ||
                caseA.status !== "open" ||
                caseA.verdict === "unaffected" ||
                !caseA.draft.trim() ||
                !actor.trim() ||
                !reason.trim() ||
                runningStep !== null
              }
              onClick={() => void handleRetainDecision("approve")}
              className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-navy px-2.5 py-2 text-xs font-semibold text-white hover:bg-navy/90 disabled:opacity-40"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-gold" />
              Approve &amp; Retain
            </button>
            <button
              type="button"
              disabled={!caseA || caseA.status !== "open" || !actor.trim() || !reason.trim() || runningStep !== null}
              onClick={() => void handleRetainDecision("reject")}
              className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg border border-rose-300 bg-rose-50 px-2.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-40"
            >
              <XCircle className="h-3.5 w-3.5" />
              Reject &amp; Retain
            </button>
          </div>
          {decisionSaved && (
            <div className="rounded border border-emerald-200 bg-emerald-50 p-2 text-[11px] font-medium text-emerald-800">
              {decisionSaved}
            </div>
          )}
        </div>

        {/* Step 3 */}
        <div className="space-y-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
          <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-slate-500">
            Step 3 · Post-Retention Reflect (Case B)
          </div>
          <p className="text-xs text-slate-600">
            Re-run <code className="text-navy">reflect</code> on Case B and inspect the live precedent citations returned by Hindsight.
          </p>
          <button
            type="button"
            disabled={!caseB || runningStep !== null}
            onClick={() => void handleReflectAfter()}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-gold px-3 py-2 text-xs font-bold text-navy hover:bg-gold/90 disabled:opacity-40"
          >
            {runningStep === "reflect" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            Reflect on Case B Now
          </button>

          {afterDetail && (
            <div className="rounded-lg border border-gold bg-gold/15 p-3 text-xs">
              <div className="flex items-center gap-1.5 font-bold text-navy">
                <span>
                  {beforeDetail?.suggestion?.action?.toUpperCase() ?? "NONE"}
                </span>
                <ArrowRight className="h-3.5 w-3.5 text-gold" />
                <span>
                  {afterDetail.suggestion ? afterDetail.suggestion.action.toUpperCase() : "NONE"}
                </span>
              </div>
              {afterDetail.suggestion ? (
                <>
                  <p className="mt-1 text-slate-800">{afterDetail.suggestion.rationale}</p>
                  <div className="mt-1.5 font-mono text-[10px] text-navy">
                    Cited IDs: {afterDetail.suggestion.sources.map((s) => s.document_id).join(", ")}
                  </div>
                </>
              ) : (
                <p className="mt-1 text-slate-600">No precedent returned by Hindsight Reflect yet.</p>
              )}
            </div>
          )}
        </div>
      </div>

      {recalledDecisions.length > 0 && (
        <SourceTrace
          hits={recalledDecisions}
          title="Recalled Precedents in Hindsight (kind:decision)"
        />
      )}
    </div>
  );
}
