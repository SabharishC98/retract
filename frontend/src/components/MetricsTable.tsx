import type { EvalMethodMetrics } from "../types";

interface MetricsTableProps {
  methods: EvalMethodMetrics[];
}

function fmtPct(val: number | undefined, range?: [number, number]) {
  if (val === undefined) return "—";
  const main = `${(val * 100).toFixed(1)}%`;
  if (!range) return main;
  return `${main} (${(range[0] * 100).toFixed(1)}–${(range[1] * 100).toFixed(1)}%)`;
}

export function MetricsTable({ methods }: MetricsTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-300 bg-white shadow-sm">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-mist/60 text-xs uppercase text-aubergine">
          <tr>
            <th className="px-4 py-3">Method</th>
            <th className="px-4 py-3">Retrieval Recall</th>
            <th className="px-4 py-3">Precision</th>
            <th className="px-4 py-3">E2E Recall</th>
            <th className="px-4 py-3">F1 (Mean & Range)</th>
            <th className="px-4 py-3">Avg Latency</th>
            <th className="px-4 py-3">TP / FP / FN</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {methods.map((m) => (
            <tr key={m.method} className="hover:bg-mist/30">
              <td className="px-4 py-3 font-medium text-slate-900">{m.method}</td>
              <td className="px-4 py-3 font-medium text-emerald-700">
                {fmtPct(m.retrieval_recall, m.retrieval_recall_range)}
              </td>
              <td className="px-4 py-3 text-slate-700">{fmtPct(m.precision, m.precision_range)}</td>
              <td className="px-4 py-3 text-slate-700">{fmtPct(m.recall, m.recall_range)}</td>
              <td className="px-4 py-3 font-semibold text-aubergine">{fmtPct(m.f1, m.f1_range)}</td>
              <td className="px-4 py-3 text-slate-700">{m.avg_latency_ms.toFixed(1)} ms</td>
              <td className="px-4 py-3 text-xs text-slate-500">
                {m.tp} / {m.fp} / {m.fn}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
