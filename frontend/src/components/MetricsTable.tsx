import type { EvalMethodMetrics } from "../types";

interface MetricsTableProps {
  methods: EvalMethodMetrics[];
}

export function MetricsTable({ methods }: MetricsTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900/70">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-800 bg-slate-950/70 text-xs uppercase text-slate-400">
          <tr>
            <th className="px-4 py-3">Method</th>
            <th className="px-4 py-3">Precision</th>
            <th className="px-4 py-3">Recall</th>
            <th className="px-4 py-3">F1</th>
            <th className="px-4 py-3">Avg Latency</th>
            <th className="px-4 py-3">TP / FP / FN</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {methods.map((m) => (
            <tr key={m.method} className="hover:bg-slate-800/40">
              <td className="px-4 py-3 font-medium text-slate-100">{m.method}</td>
              <td className="px-4 py-3 text-slate-300">{(m.precision * 100).toFixed(1)}%</td>
              <td className="px-4 py-3 text-slate-300">{(m.recall * 100).toFixed(1)}%</td>
              <td className="px-4 py-3 font-semibold text-indigo-300">{(m.f1 * 100).toFixed(1)}%</td>
              <td className="px-4 py-3 text-slate-300">{m.avg_latency_ms.toFixed(1)} ms</td>
              <td className="px-4 py-3 text-xs text-slate-400">
                {m.tp} / {m.fp} / {m.fn}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
