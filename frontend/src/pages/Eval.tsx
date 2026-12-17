import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "../api";
import { MetricsTable } from "../components/MetricsTable";
import type { EvalResults } from "../types";

export function Eval() {
  const [results, setResults] = useState<EvalResults | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getEvalResults()
      .then(setResults)
      .catch((err) => setError(err.message || "Evaluation results not available"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center gap-2 py-12 text-sm text-slate-400">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading evaluation metrics...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Evaluation Benchmark</h2>
        <p className="text-xs text-slate-400">
          Comparing Memory OFF, Plain Vector Search (sentence-transformers), and Hindsight using the same LLM judge.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-300">
          {error}
        </div>
      )}

      {results ? (
        <>
          <div className="flex flex-wrap gap-4 text-xs text-slate-400">
            <span>Dataset size: {results.dataset_size} cases</span>
            {results.num_runs && <span>Runs: {results.num_runs}x (live Hindsight + Groq)</span>}
            {results.bank_id && <span>Eval Bank: {results.bank_id}</span>}
            <span>Generated: {new Date(results.generated_at).toLocaleString()}</span>
          </div>
          <MetricsTable methods={results.methods} />
        </>
      ) : (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-500">
          No evaluation results found yet. Run <code>python -m eval.run_eval</code> in the backend.
        </div>
      )}
    </div>
  );
}
