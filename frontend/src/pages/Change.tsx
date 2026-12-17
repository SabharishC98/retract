import { useEffect, useState } from "react";
import { AlertCircle, Loader2, Play, PlusCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { MemoryToggle } from "../components/MemoryToggle";
import type { AnalyzeResponse, ChangeRecord, Policy } from "../types";

export function Change() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [changes, setChanges] = useState<ChangeRecord[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>("");
  const [newText, setNewText] = useState<string>("");
  const [effectiveAt, setEffectiveAt] = useState<string>(new Date().toISOString().slice(0, 16));
  const [useMemory, setUseMemory] = useState<boolean>(true);
  const [analyzeNote, setAnalyzeNote] = useState<AnalyzeResponse | null>(null);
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

  // Poll running changes
  useEffect(() => {
    const hasRunning = changes.some((c) => c.status === "running");
    if (!hasRunning) return;
    const timer = setInterval(() => {
      api.listChanges().then(setChanges).catch(() => {});
    }, 1500);
    return () => clearInterval(timer);
  }, [changes]);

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
      <div className="flex items-center gap-2 py-12 text-sm text-slate-400">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading policy changes...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">Publish & Analyze Policy Change</h2>
          <p className="text-xs text-slate-400">
            Update an active policy version, then discover affected customer promises via Hindsight.
          </p>
        </div>
        <MemoryToggle enabled={useMemory} onChange={setUseMemory} />
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {analyzeNote && (
        <div className="rounded-lg border border-indigo-500/40 bg-indigo-500/10 p-3 text-sm text-indigo-200">
          {analyzeNote.message || `Analysis status: ${analyzeNote.status}`}
        </div>
      )}

      <form
        onSubmit={handlePublish}
        className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4"
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">Policy Key</label>
            <select
              value={selectedKey}
              onChange={(e) => {
                const k = e.target.value;
                setSelectedKey(k);
                const p = activePolicies.find((ap) => ap.key === k);
                if (p) setNewText(p.text);
              }}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              {activePolicies.map((p) => (
                <option key={p.id} value={p.key}>
                  {p.key} (currently v{p.version})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">Effective At</label>
            <input
              type="datetime-local"
              value={effectiveAt}
              onChange={(e) => setEffectiveAt(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">
              Current Active Policy (v{currentPolicy?.version ?? "?"})
            </label>
            <div className="min-h-[100px] rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-sm text-slate-400">
              {currentPolicy?.text || "Select a policy"}
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">New Policy Text</label>
            <textarea
              rows={4}
              value={newText}
              onChange={(e) => setNewText(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting || !selectedKey || !newText.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-40"
          >
            <PlusCircle className="h-4 w-4" />
            Publish Change
          </button>
        </div>
      </form>

      <div className="space-y-3">
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Published Changes ({changes.length})
        </h3>
        {changes.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-center text-sm text-slate-500">
            No policy changes published yet.
          </div>
        ) : (
          changes.map((ch) => (
            <div
              key={ch.id}
              className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-slate-100">
                    Change #{ch.id} · {ch.policy_key}
                  </span>
                  <span className="ml-2 text-xs text-slate-400">
                    v{ch.old_version} → v{ch.new_version}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-2 py-0.5 text-xs font-medium ${
                      ch.status === "done"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : ch.status === "running"
                        ? "bg-amber-500/20 text-amber-300"
                        : ch.status === "failed"
                        ? "bg-rose-500/20 text-rose-300"
                        : "bg-slate-800 text-slate-300"
                    }`}
                  >
                    {ch.status}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleAnalyze(ch.id)}
                    disabled={ch.status === "running"}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
                  >
                    {ch.status === "running" ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Play className="h-3.5 w-3.5" />
                    )}
                    Analyze ({useMemory ? "Memory ON" : "Memory OFF"})
                  </button>
                  <Link
                    to={`/cases?change=${ch.id}`}
                    className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
                  >
                    View Cases ({ch.counts.total})
                  </Link>
                </div>
              </div>

              {(ch.old_text || ch.new_text) && (
                <div className="grid grid-cols-1 gap-2 text-xs md:grid-cols-2">
                  <div className="rounded border border-rose-500/20 bg-rose-500/5 p-2.5 text-slate-300">
                    <span className="mb-1 block font-semibold text-rose-300">
                      Old (v{ch.old_version})
                    </span>
                    {ch.old_text}
                  </div>
                  <div className="rounded border border-emerald-500/20 bg-emerald-500/5 p-2.5 text-slate-300">
                    <span className="mb-1 block font-semibold text-emerald-300">
                      New (v{ch.new_version})
                    </span>
                    {ch.new_text}
                  </div>
                </div>
              )}

              {ch.error && <p className="text-xs text-rose-400">Error: {ch.error}</p>}

              <div className="grid grid-cols-1 gap-2 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs sm:grid-cols-3">
                <div>
                  <span className="text-slate-400">Customers Affected</span>
                  <div className="text-base font-semibold text-rose-300">{ch.counts.affected}</div>
                </div>
                <div>
                  <span className="text-slate-400">Total Deal Value at Risk</span>
                  <div className="text-base font-semibold text-amber-300">
                    ${ch.counts.deal_value_at_risk.toLocaleString()}
                  </div>
                </div>
                <div>
                  <span className="text-slate-400">Renewals Within 60 Days</span>
                  <div className="text-base font-semibold text-indigo-300">
                    {ch.counts.renewals_within_60d}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-2 text-xs md:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-950/40 p-2.5 text-slate-400">
                  <span className="font-semibold text-slate-300">Memory OFF Baseline:</span>{" "}
                  0 candidates discovered (no recall across past chats).
                </div>
                <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-2.5 text-slate-300">
                  <span className="font-semibold text-emerald-300">Memory ON (Hindsight):</span>{" "}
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
