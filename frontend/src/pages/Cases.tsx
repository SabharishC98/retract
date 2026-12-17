import { useEffect, useRef, useState } from "react";
import { Loader2, Sparkles } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { CaseCard } from "../components/CaseCard";
import { DraftEditor } from "../components/DraftEditor";
import { SourceTrace } from "../components/SourceTrace";
import { CheckOutlineIcon } from "../components/ThemeIcons";
import type { CaseDetail, CaseListItem, ChangeRecord } from "../types";

export function Cases() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [changes, setChanges] = useState<ChangeRecord[]>([]);
  const [changeId, setChangeId] = useState<number | null>(() => {
    const q = searchParams.get("change");
    return q ? Number(q) : null;
  });
  const [verdictFilter, setVerdictFilter] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadingDetail, setLoadingDetail] = useState<boolean>(false);
  const [saving, setSaving] = useState<boolean>(false);
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const detailRef = useRef<HTMLDivElement | null>(null);

  function showToast(msg: string) {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  }

  useEffect(() => {
    api
      .listChanges()
      .then((list) => {
        setChanges(list);
        if (!changeId && list.length > 0) {
          setChangeId(list[0].id);
        }
      })
      .catch((err) => setError(err.message || "Failed to load changes"))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function refreshCases(cid: number) {
    const list = await api.listChangeCases(cid, {
      verdict: verdictFilter || undefined,
      status: statusFilter || undefined,
    });
    setCases(list);
    if (list.length > 0) {
      const targetId =
        selectedCaseId && list.some((c) => c.id === selectedCaseId) ? selectedCaseId : list[0].id;
      setSelectedCaseId(targetId);
      const d = await api.getCase(targetId);
      setDetail(d);
    } else {
      setSelectedCaseId(null);
      setDetail(null);
    }
  }

  useEffect(() => {
    if (!changeId) return;
    setLoading(true);
    refreshCases(changeId)
      .catch((err) => setError(err.message || "Failed to load cases"))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [changeId, verdictFilter, statusFilter]);

  async function handleSelectCase(id: number) {
    setSelectedCaseId(id);
    setLoadingDetail(true);
    setError(null);
    if (window.innerWidth < 768) {
      detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    try {
      const d = await api.getCase(id);
      setDetail(d);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load case detail");
    } finally {
      setLoadingDetail(false);
    }
  }

  const filteredCases = cases.filter((c) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      c.customer_name.toLowerCase().includes(q) ||
      c.quote.toLowerCase().includes(q) ||
      c.claim.toLowerCase().includes(q)
    );
  });

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement) {
        return;
      }
      if (!filteredCases.length) return;
      const idx = filteredCases.findIndex((c) => c.id === selectedCaseId);
      if (e.key === "ArrowDown" || e.key === "j") {
        e.preventDefault();
        const next = filteredCases[Math.min(filteredCases.length - 1, idx + 1)];
        if (next) void handleSelectCase(next.id);
      } else if (e.key === "ArrowUp" || e.key === "k") {
        e.preventDefault();
        const prev = filteredCases[Math.max(0, idx - 1)];
        if (prev) void handleSelectCase(prev.id);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filteredCases, selectedCaseId]);

  async function handleSaveDraft(text: string) {
    if (!selectedCaseId || !changeId) return;
    setSaving(true);
    setError(null);
    try {
      await api.updateDraft(selectedCaseId, text);
      await refreshCases(changeId);
      showToast("Draft saved.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save draft");
    } finally {
      setSaving(false);
    }
  }

  async function handleDecide(action: "approve" | "reject", reason: string, actor: string) {
    if (!selectedCaseId || !changeId) return;
    setSaving(true);
    setError(null);
    try {
      await api.decideCase(selectedCaseId, { action, reason, actor });
      await refreshCases(changeId);
      showToast(`Case ${action === "approve" ? "approved" : "rejected"} and retained in Hindsight.`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to submit decision");
    } finally {
      setSaving(false);
    }
  }

  async function handleApplySuggestion() {
    if (!selectedCaseId || !changeId) return;
    setSaving(true);
    setError(null);
    try {
      await api.applySuggestion(selectedCaseId);
      await refreshCases(changeId);
      showToast("Learned suggestion applied to draft.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to apply suggestion");
    } finally {
      setSaving(false);
    }
  }

  async function handleSend() {
    if (!selectedCaseId || !changeId) return;
    setSaving(true);
    setError(null);
    try {
      await api.sendCase(selectedCaseId);
      await refreshCases(changeId);
      showToast("Simulated send recorded & promise marked corrected.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-sm border border-gold/45 bg-[#fbfaf5] p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <label className="font-mono text-xs font-medium text-slate-600">
              Change
              <select
                value={changeId ?? ""}
                onChange={(e) => {
                  const v = Number(e.target.value);
                  setChangeId(v);
                  setSearchParams({ change: String(v) });
                }}
                className="ml-2 rounded-sm border border-slate-300 bg-white px-3 py-1.5 font-sans text-sm text-slate-900 focus:border-navy focus:outline-none"
              >
                {changes.map((c) => (
                  <option key={c.id} value={c.id}>
                    #{c.id} {c.policy_key} (v{c.old_version} → v{c.new_version})
                  </option>
                ))}
              </select>
            </label>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter customer or quote..."
              className="w-52 rounded-sm border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-navy focus:outline-none"
            />
          </div>
          <span className="font-mono text-[11px] text-slate-500">
            {filteredCases.length} cases · Use ↑ / ↓ keys
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {["", "affected", "unsure", "unaffected"].map((v) => (
            <button
              key={v || "all-v"}
              type="button"
              onClick={() => setVerdictFilter(v)}
              className={`rounded-sm border px-2.5 py-1 font-mono text-[11px] uppercase transition ${
                verdictFilter === v
                  ? "border-navy bg-navy text-white"
                  : "border-gold/40 bg-white text-slate-700 hover:border-navy/50"
              }`}
            >
              {v || "All Verdicts"}
            </button>
          ))}
          <span className="mx-1 text-slate-300">|</span>
          {["", "open", "approved", "rejected", "sent"].map((s) => (
            <button
              key={s || "all-s"}
              type="button"
              onClick={() => setStatusFilter(s)}
              className={`rounded-sm border px-2.5 py-1 font-mono text-[11px] uppercase transition ${
                statusFilter === s
                  ? "border-gold bg-gold/25 font-bold text-navy"
                  : "border-slate-200 bg-white text-slate-600 hover:border-gold"
              }`}
            >
              {s || "All Statuses"}
            </button>
          ))}
        </div>
      </div>

      {toast && (
        <div className="flex items-center gap-2 rounded-sm border border-navy bg-navy px-4 py-2.5 font-mono text-xs font-medium text-gold shadow-[3px_3px_0px_#b89a5a]">
          <CheckOutlineIcon className="h-4 w-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin text-navy" /> Loading cases...
        </div>
      ) : cases.length === 0 ? (
        <div className="rounded-xl border border-slate-300 bg-white p-8 text-center text-sm text-slate-600 shadow-sm">
          No cases found for this change. Publish and analyze a policy change first.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="max-h-[72vh] space-y-2.5 overflow-y-auto pr-1">
            {filteredCases.map((item) => (
              <CaseCard
                key={item.id}
                item={item}
                selected={item.id === selectedCaseId}
                onSelect={() => handleSelectCase(item.id)}
              />
            ))}
          </div>

          <div ref={detailRef} className="space-y-4 md:col-span-2">
            {loadingDetail ? (
              <div className="flex items-center gap-2 rounded-xl border border-slate-300 bg-white p-6 text-sm text-slate-600 shadow-sm">
                <Loader2 className="h-4 w-4 animate-spin text-navy" /> Loading case details & precedent reflection...
              </div>
            ) : (
              detail && (
                <>
                  <div className="space-y-3 rounded-sm border border-gold/50 bg-[#fbfaf5] p-5 shadow-[3px_3px_0px_rgba(29,39,31,0.08)]">
                    <div className="flex flex-wrap items-start justify-between gap-2 border-b border-gold/30 pb-3">
                      <div>
                        <div className="font-mono text-[10px] uppercase tracking-widest text-[#526d54]">
                          Exhibit // {detail.case.document_id}
                        </div>
                        <h3 className="font-serif text-2xl font-bold text-navy">
                          {detail.case.customer_name}
                        </h3>
                        <p className="tabular-nums font-mono text-xs text-slate-600">
                          {detail.case.customer_plan} · ${detail.case.deal_value.toLocaleString()}
                          {detail.case.renewal_date ? ` · Renews ${detail.case.renewal_date}` : ""}
                        </p>
                      </div>
                      <span className="tabular-nums rounded-sm border border-navy bg-navy px-3 py-1 font-mono text-xs font-bold text-[#b9cab6]">
                        RISK {detail.case.risk_score.toFixed(1)} / 100
                      </span>
                    </div>

                    <div className="relative rounded-sm border border-gold/40 bg-sand/35 p-4 text-xs">
                      <div className="mb-1.5 flex items-center justify-between font-mono text-[10px] uppercase tracking-wider text-slate-500">
                        <span>Verbatim Agent Promise</span>
                        <span>{detail.case.conditional ? "Conditional" : "Unconditional"}</span>
                      </div>
                      <blockquote className="border-l-4 border-gold pl-3 font-serif text-base italic text-navy">
                        "{detail.case.quote}"
                      </blockquote>
                      <p className="mt-2.5 text-slate-700">
                        <span className="font-mono text-[11px] font-semibold uppercase text-navy">Claim:</span>{" "}
                        {detail.case.claim}
                      </p>
                      <p className="mt-1 text-slate-700">
                        <span className="font-mono text-[11px] font-semibold uppercase text-navy">Verdict Reason:</span>{" "}
                        {detail.case.reason}
                      </p>
                    </div>

                    <div className="grid grid-cols-2 gap-2 border-t border-gold/30 pt-3 text-[11px] sm:grid-cols-4">
                      <div className="rounded-sm border border-slate-200 bg-white p-2">
                        <div className="font-mono text-[9px] uppercase text-slate-500">1. Historical Policy</div>
                        <div className="font-mono font-semibold text-navy">
                          {detail.case.policy_key} v{detail.case.policy_version}
                        </div>
                      </div>
                      <div className="rounded-sm border border-slate-200 bg-white p-2">
                        <div className="font-mono text-[9px] uppercase text-slate-500">2. Promise Captured</div>
                        <div className="truncate font-mono font-semibold text-navy" title={detail.case.conversation_id}>
                          conv:{detail.case.conversation_id}
                        </div>
                      </div>
                      <div className="rounded-sm border border-slate-200 bg-white p-2">
                        <div className="font-mono text-[9px] uppercase text-slate-500">3. Impact Verdict</div>
                        <div className="font-mono font-semibold uppercase text-navy">{detail.case.verdict}</div>
                      </div>
                      <div className="rounded-sm border border-slate-200 bg-white p-2">
                        <div className="font-mono text-[9px] uppercase text-slate-500">4. Review State</div>
                        <div className="font-mono font-semibold uppercase text-navy">
                          {detail.case.status === "sent" ? "sent (simulated)" : detail.case.status}
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm md:grid-cols-2">
                    <div className="rounded-lg border border-slate-200 bg-sand/45 p-3">
                      <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-600">
                        Round 1 · Cold Start (No Precedents)
                      </div>
                      <p className="text-xs text-slate-600">
                        Before human decisions are retained, Hindsight Reflect returns{" "}
                        <span className="font-medium text-slate-900">no suggestion</span>. Drafts stay neutral.
                      </p>
                    </div>
                    <div
                      className={`rounded-lg border p-3 ${
                        detail.suggestion
                          ? "border-gold bg-gold/15"
                          : "border-slate-200 bg-sand/45"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2 text-xs font-semibold uppercase tracking-wider text-navy">
                        <span className="inline-flex items-center gap-1.5">
                          <Sparkles className="h-3.5 w-3.5 text-gold" />
                          Round 2 · Learned Suggestion
                        </span>
                        {detail.suggestion &&
                          (detail.case.status === "open" || detail.case.status === "approved") && (
                            <button
                              type="button"
                              disabled={saving}
                              onClick={handleApplySuggestion}
                              className="rounded bg-navy px-2.5 py-1 text-[11px] font-semibold normal-case text-white hover:bg-navy/90 disabled:opacity-40"
                            >
                              Apply Suggestion to Draft
                            </button>
                          )}
                      </div>
                      {detail.suggestion ? (
                        <div className="space-y-2">
                          <div className="text-xs font-bold text-navy">
                            {detail.suggestion.action.toUpperCase()} (pending human approval)
                          </div>
                          <p className="text-xs text-slate-800">{detail.suggestion.rationale}</p>
                          <SourceTrace
                            hits={detail.suggestion.sources}
                            title="Cited Past Decisions (Hindsight Reflect)"
                          />
                        </div>
                      ) : (
                        <p className="text-xs text-slate-600">
                          No past decisions retained yet. Approve or reject cases to teach Hindsight for the next change.
                        </p>
                      )}
                    </div>
                  </div>

                  <DraftEditor
                    item={detail.case}
                    saving={saving}
                    onSaveDraft={handleSaveDraft}
                    onDecide={handleDecide}
                    onSend={handleSend}
                  />
                </>
              )
            )}
          </div>
        </div>
      )}
    </div>
  );
}
