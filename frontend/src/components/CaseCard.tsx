import type { CaseListItem } from "../types";

interface CaseCardProps {
  item: CaseListItem;
  selected: boolean;
  onSelect: () => void;
}

const VERDICT_STYLES: Record<string, string> = {
  affected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  unsure: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  unaffected: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
};

const STATUS_STYLES: Record<string, string> = {
  open: "bg-slate-800 text-slate-300",
  approved: "bg-indigo-500/20 text-indigo-300",
  rejected: "bg-slate-800 text-slate-500 line-through",
  sent: "bg-emerald-500/20 text-emerald-300",
};

export function CaseCard({ item, selected, onSelect }: CaseCardProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-xl border p-3.5 text-left transition ${
        selected
          ? "border-indigo-500 bg-indigo-950/30 shadow-sm"
          : "border-slate-800 bg-slate-900/60 hover:border-slate-700 hover:bg-slate-900"
      }`}
    >
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="font-semibold text-slate-100">{item.customer_name}</span>
        <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs font-semibold text-amber-300">
          Risk {item.risk_score.toFixed(1)}
        </span>
      </div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5 text-xs">
        <span className={`rounded border px-1.5 py-0.5 font-medium ${VERDICT_STYLES[item.verdict] || ""}`}>
          {item.verdict}
        </span>
        <span className={`rounded px-1.5 py-0.5 font-medium ${STATUS_STYLES[item.status] || ""}`}>
          {item.status}
        </span>
        <span className="text-slate-400">
          {item.customer_plan} · ${item.deal_value.toLocaleString()}
        </span>
      </div>
      <p className="line-clamp-2 text-xs text-slate-400">"{item.quote}"</p>
    </button>
  );
}
