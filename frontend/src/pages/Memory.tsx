import { useState } from "react";
import { Loader2, Search } from "lucide-react";
import { api } from "../api";
import { SourceTrace } from "../components/SourceTrace";
import type { Hit } from "../types";

export function Memory() {
  const [query, setQuery] = useState<string>("");
  const [kind, setKind] = useState<string>("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [searched, setSearched] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim() || loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.searchMemory(query.trim(), kind || undefined);
      setHits(res.hits);
      setSearched(true);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Memory search failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Hindsight Memory Search</h2>
        <p className="text-xs text-slate-400">
          Query retained promises, policies, and past human decisions directly from the Hindsight bank.
        </p>
      </div>

      <form
        onSubmit={handleSearch}
        className="flex flex-wrap gap-2 rounded-xl border border-slate-800 bg-slate-900/70 p-4"
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search memory (e.g., SAML SSO Pro plan grandfather)"
          className="min-w-[240px] flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
        />
        <select
          value={kind}
          onChange={(e) => setKind(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
        >
          <option value="">All kinds</option>
          <option value="promise">kind:promise</option>
          <option value="policy">kind:policy</option>
          <option value="decision">kind:decision</option>
        </select>
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-40"
        >
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
          Search
        </button>
      </form>

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {searched ? (
        <SourceTrace
          hits={hits}
          title="Search Results"
          emptyText="No matching documents found in Hindsight."
        />
      ) : (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-500">
          Enter a query above to search Hindsight memory.
        </div>
      )}
    </div>
  );
}
