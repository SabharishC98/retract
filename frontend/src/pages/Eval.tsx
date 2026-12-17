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
      <div className="flex items-center gap-2 py-12 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-aubergine" /> Loading evaluation metrics...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-lg font-bold text-aubergine">Evaluation Benchmark</h2>
        <p className="text-xs text-slate-600">
          Comparing Memory OFF, Plain Vector Search (sentence-transformers), and Hindsight using the same LLM judge.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-marigold bg-marigold/15 p-3 text-sm text-aubergine">
          {error}
        </div>
      )}

      {results ? (
        <>
          <div className="flex flex-wrap gap-4 text-xs text-slate-600">
            <span>Dataset size: {results.dataset_size} cases</span>
            {results.num_runs && <span>Runs: {results.num_runs}x (live Hindsight + Groq)</span>}
            {results.bank_id && <span>Eval Bank: {results.bank_id}</span>}
            <span>Generated: {new Date(results.generated_at).toLocaleString()}</span>
          </div>
          <MetricsTable methods={results.methods} />

          {results.learning_curve && results.learning_curve.length > 0 && (
            <div className="rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
              <h3 className="mb-1 text-sm font-semibold text-aubergine">
                Learning Curve · Suggestion Accuracy vs Retained Decisions (Hindsight Reflect)
              </h3>
              <p className="mb-4 text-xs text-slate-600">
                Held-out human decision accuracy measured at 0, 5, and 15 retained precedents.
              </p>
              <div className="space-y-3">
                {results.learning_curve.map((pt) => (
                  <div key={pt.decisions} className="space-y-1">
                    <div className="flex justify-between text-xs text-slate-700">
                      <span>{pt.decisions} retained decisions</span>
                      <span className="font-semibold text-aubergine">
                        {(pt.accuracy * 100).toFixed(1)}% ({pt.correct}/{pt.total})
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-mist">
                      <div
                        className="h-full rounded-full bg-aubergine transition-all"
                        style={{ width: `${Math.round(pt.accuracy * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      ) : (
        <div className="rounded-xl border border-slate-300 bg-white p-8 text-center text-sm text-slate-600 shadow-sm">
          No evaluation results found yet. Run <code>python -m eval.run_eval</code> in the backend.
        </div>
      )}
    </div>
  );
}
