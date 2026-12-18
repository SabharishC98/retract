import { useEffect, useState } from "react";
import { AlertCircle, Loader2, Play, PlusCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { BlastRadiusGraph } from "../components/BlastRadiusGraph";
import { MemoryToggle } from "../components/MemoryToggle";
import type { AnalyzeResponse, CaseListItem, ChangeRecord, Policy } from "../types";

function toLocalDateTimeInputValue(d: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function Change() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [changes, setChanges] = useState<ChangeRecord[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>("");
  const [newText, setNewText] = useState<string>("");
  const [effectiveAt, setEffectiveAt] = useState<string>(() => toLocalDateTimeInputValue());
  const [useMemory, setUseMemory] = useState<boolean>(true);
  const [analyzeNote, setAnalyzeNote] = useState<AnalyzeResponse | null>(null);
  const [featuredCases, setFeaturedCases] = useState<CaseListItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  async function loadAll() {
    const [pols, chgs] = await Promise.all([api.listPolicies(), api.listChanges()]);
    setPolicies(pols);
    setChanges(chgs);
    if (!selectedKey && pols.length > 0) {
      const activePol = pols.find((p) => p.active) || pols[0];
      setSelectedKey(activePol.key);
      setNewText(activePol.text);
    }
  }

  useEffect(() => {
    setLoading(true);
    loadAll()
      .catch((err) => setError(err.message || "Failed to load policies and changes"))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const hasRunning = changes.some((c) => c.status === "running");
    if (!hasRunning) return;
    const timer = setInterval(() => {
      api.listChanges().then(setChanges).catch(() => {});
    }, 1500);
    return () => clearInterval(timer);
  }, [changes]);

  const featuredChange = changes.find((c) => c.counts.total > 0) || changes[0] || null;
  const featuredChangeId = featuredChange?.id ?? null;
  const featuredChangeStatus = featuredChange?.status ?? null;
  const featuredChangeTotal = featuredChange?.counts.total ?? 0;

  useEffect(() => {
    if (!featuredChangeId) {
      setFeaturedCases([]);
      return;
    }
    let active = true;
    api
      .listChangeCases(featuredChangeId)
      .then((list) => {
        if (active) setFeaturedCases(list);
      })
      .catch(() => {
        if (active) setFeaturedCases([]);
      });
    return () => {
      active = false;
    };
  }, [featuredChangeId, featuredChangeStatus, featuredChangeTotal]);

  const nowMs = Date.now();
  const activePolicies = Object.values(
    policies
      .filter((p) => new Date(p.effective_at).getTime() <= nowMs)
      .reduce<Record<string, Policy>>((acc, p) => {
        if (!acc[p.key] || p.version > acc[p.key].version) {
          acc[p.key] = p;
        }
        return acc;
      }, {})
  );
  const currentPolicy = activePolicies.find((p) => p.key === selectedKey);

  async function handlePublish(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedKey || !newText.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    setAnalyzeNote(null);
    try {
      await api.publishChange(selectedKey, {
        new_text: newText.trim(),
        effective_at: new Date(effectiveAt).toISOString(),
      });
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to publish change");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleAnalyze(changeId: number) {
    setError(null);
    setAnalyzeNote(null);
    try {
      const res = await api.analyzeChange(changeId, useMemory);
      setAnalyzeNote(res);
      await loadAll();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to trigger analysis");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 py-12 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-navy" /> Loading policy changes...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-end">
        <MemoryToggle enabled={useMemory} onChange={setUseMemory} />
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {analyzeNote && (
        <div className="rounded-lg border border-gold bg-gold/15 p-3 text-sm font-medium text-navy">
          {analyzeNote.message || `Analysis status: ${analyzeNote.status}`}
        </div>
      )}

      {featuredChange && (
        <BlastRadiusGraph
          change={featuredChange}
          cases={featuredCases}
          memoryEnabled={useMemory}
        />
      )}

      <form
        onSubmit={handlePublish}
        className="space-y-4 rounded-xl border border-slate-300 bg-white p-4 shadow-sm"
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="change-policy-key" className="mb-1 block text-xs font-medium text-slate-600">
              Policy Key
            </label>
            <select
              id="change-policy-key"
              value={selectedKey}
              onChange={(e) => {
                const k = e.target.value;
                setSelectedKey(k);
                const p = activePolicies.find((ap) => ap.key === k);
                if (p) setNewText(p.text);
              }}
              className="w-full rounded-lg border border-slate-300 bg-sand/40 px-3 py-2 text-sm text-slate-900 focus:border-navy focus:outline-none"
            >
              {activePolicies.map((p) => (
                <option key={p.id} value={p.key}>
                  {p.key} (currently v{p.version})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="change-effective-at" className="mb-1 block text-xs font-medium text-slate-600">
              Effective At
            </label>
            <input
              id="change-effective-at"
              type="datetime-local"
              value={effectiveAt}
              onChange={(e) => setEffectiveAt(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-sand/40 px-3 py-2 text-sm text-slate-900 focus:border-navy focus:outline-none"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">
              Current Active Policy (v{currentPolicy?.version ?? "?"})
            </label>
            <div className="min-h-[100px] rounded-lg border border-slate-200 bg-sand/45 p-3 text-sm text-slate-700">
              {currentPolicy?.text || "Select a policy"}
            </div>
          </div>
          <div>
            <label htmlFor="change-new-text" className="mb-1 block text-xs font-medium text-slate-600">
              New Policy Text
            </label>
            <textarea
              id="change-new-text"
              rows={4}
              value={newText}
              onChange={(e) => setNewText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm text-slate-900 focus:border-navy focus:outline-none"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting || !selectedKey || !newText.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-4 py-2 text-sm font-semibold text-white hover:bg-navy/90 disabled:opacity-40"
          >
            <PlusCircle className="h-4 w-4 text-gold" />
            Publish Change
          </button>
        </div>
      </form>

      <div className="space-y-3">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-navy">
          Published Changes ({changes.length})
        </h3>
        {changes.length === 0 ? (
          <div className="rounded-xl border border-slate-300 bg-white p-6 text-center text-sm text-slate-500 shadow-sm">
            No policy changes published yet.
          </div>
        ) : (
          changes.map((ch) => (
            <div
              key={ch.id}
              className="space-y-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-navy">
                    Change #{ch.id} · {ch.policy_key}
                  </span>
                  <span className="ml-2 text-xs text-slate-500">
                    v{ch.old_version} → v{ch.new_version}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium ${
                      ch.status === "done"
                        ? "bg-emerald-100 text-emerald-800"
                        : ch.status === "running"
                        ? "bg-gold/25 text-navy"
                        : ch.status === "failed"
                        ? "bg-rose-100 text-rose-800"
                        : "bg-sand text-slate-700"
                    }`}
                  >
                    {ch.status}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleAnalyze(ch.id)}
                    disabled={ch.status === "running"}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy/90 disabled:opacity-40"
                  >
                    {ch.status === "running" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin text-gold" />
                    ) : (
                      <Play className="h-3.5 w-3.5 text-gold" />
                    )}
                    Analyze ({useMemory ? "Memory ON" : "Memory OFF"})
                  </button>
                  <Link
                    to={`/cases?change=${ch.id}`}
                    className="rounded-lg border border-slate-300 bg-sand px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-300/70"
                  >
                    View Cases ({ch.counts.total})
                  </Link>
                </div>
              </div>

              {(ch.old_text || ch.new_text) && (() => {
                const oldWords = (ch.old_text || "").split(/\s+/).filter(Boolean);
                const newWords = (ch.new_text || "").split(/\s+/).filter(Boolean);
                const oldSet = new Set(oldWords);
                const newSet = new Set(newWords);
                return (
                  <div className="grid grid-cols-1 gap-2 text-xs md:grid-cols-2">
                    <div className="rounded border border-rose-200 bg-rose-50/70 p-2.5 text-slate-800">
                      <span className="mb-1 block font-mono text-[10px] font-semibold uppercase tracking-wider text-rose-700">
                        Historical Policy (v{ch.old_version})
                      </span>
                      <div className="leading-relaxed">
                        {oldWords.map((w, idx) => (
                          <span
                            key={`o-${idx}`}
                            className={!newSet.has(w) ? "rounded bg-rose-200/80 px-0.5 line-through" : ""}
                          >
                            {w}{" "}
                          </span>
                        ))}
                      </div>
                    </div>
                    <div className="rounded border border-emerald-200 bg-emerald-50/70 p-2.5 text-slate-800">
                      <span className="mb-1 block font-mono text-[10px] font-semibold uppercase tracking-wider text-emerald-800">
                        Updated Policy (v{ch.new_version})
                      </span>
                      <div className="leading-relaxed">
                        {newWords.map((w, idx) => (
                          <span
                            key={`n-${idx}`}
                            className={!oldSet.has(w) ? "rounded bg-emerald-200/80 px-0.5 font-semibold" : ""}
                          >
                            {w}{" "}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                );
              })()}

              {ch.error && <p className="text-xs text-rose-700">Error: {ch.error}</p>}

              <div className="grid grid-cols-1 gap-0 divide-y divide-gold/30 rounded-sm border border-gold/50 bg-[#fcfaf6] text-xs sm:grid-cols-3 sm:divide-x sm:divide-y-0">
                <div className="p-3.5">
                  <span className="font-mono text-[10px] uppercase tracking-widest text-slate-500">
                    Customers Affected
                  </span>
                  <div className="tabular-nums mt-1 font-serif text-2xl font-bold text-rose-700">
                    {ch.counts.affected}
                  </div>
                </div>
                <div className="p-3.5">
                  <span className="font-mono text-[10px] uppercase tracking-widest text-slate-500">
                    Deal Value at Risk
                  </span>
                  <div className="tabular-nums mt-1 font-serif text-2xl font-bold text-navy">
                    ${ch.counts.deal_value_at_risk.toLocaleString()}
                  </div>
                </div>
                <div className="p-3.5">
                  <span className="font-mono text-[10px] uppercase tracking-widest text-slate-500">
                    Renewals &le; 60 Days
                  </span>
                  <div className="tabular-nums mt-1 font-serif text-2xl font-bold text-navy">
                    {ch.counts.renewals_within_60d}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-2 text-xs md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 bg-sand/40 p-2.5 text-slate-600">
                  <span className="font-semibold text-slate-800">Memory OFF Baseline:</span>{" "}
                  0 candidates discovered (no recall across past chats).
                </div>
                <div className="rounded-lg border border-gold/50 bg-gold/15 p-2.5 text-slate-800">
                  <span className="font-semibold text-navy">Memory ON (Hindsight):</span>{" "}
                  {ch.counts.total} candidates ({ch.counts.affected} affected · {ch.counts.unsure} unsure ·{" "}
                  {ch.counts.unaffected} unaffected).
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
