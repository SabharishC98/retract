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
        <Loader2 className="h-4 w-4 animate-spin text-navy" /> Loading evaluation metrics...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-gold bg-gold/15 p-3 text-sm text-navy">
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

          <div className="rounded-xl border border-gold/50 bg-[#fcfaf6] p-4 text-xs text-slate-700 shadow-sm">
            <div className="mb-1 font-mono text-[10px] font-bold uppercase tracking-widest text-navy">
              Evaluation Methodology &amp; Limitations
            </div>
            <ul className="list-disc space-y-1 pl-4">
              <li>
                All <strong>{results.dataset_size}</strong> retrieval/impact cases and <strong>6</strong> held-out learning cases are <strong>synthetic</strong>.
              </li>
              <li>
                On this committed single-run benchmark (<code>--runs 1</code> due to Groq&apos;s 100 RPD quota), Hindsight and plain vector search tied (<strong>100.0%</strong> retrieval recall, <strong>92.5%</strong> F1, <strong>3</strong> unsure verdicts reported separately).
              </li>
              <li>
                Across earlier runs, retrieval recall varied (Hindsight 87.5–100%, plain vector search 90–100%); we do not claim Hindsight outperforms vector search on this synthetic dataset.
              </li>
            </ul>
          </div>

          {results.learning_curve && results.learning_curve.length > 0 && (
            <div className="rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
              <h3 className="mb-1 text-sm font-semibold text-navy">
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
                      <span className="font-semibold text-navy">
                        {(pt.accuracy * 100).toFixed(1)}% ({pt.correct}/{pt.total})
                      </span>
                    </div>
                    <div className="h-2.5 w-full overflow-hidden rounded-full bg-sand">
                      <div
                        className="h-full rounded-full bg-navy transition-all"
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
