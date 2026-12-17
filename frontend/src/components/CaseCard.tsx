import type { CaseListItem } from "../types";

interface CaseCardProps {
  item: CaseListItem;
  selected: boolean;
  onSelect: () => void;
}

const VERDICT_STYLES: Record<string, string> = {
  affected: "bg-rose-50 text-rose-700 border-rose-200",
  unsure: "bg-marigold/20 text-aubergine border-marigold/50",
  unaffected: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

const STATUS_STYLES: Record<string, string> = {
  open: "bg-mist text-slate-700",
  approved: "bg-aubergine/10 text-aubergine",
  rejected: "bg-slate-200 text-slate-500 line-through",
  sent: "bg-emerald-100 text-emerald-800",
};

export function CaseCard({ item, selected, onSelect }: CaseCardProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-xl border p-3.5 text-left transition ${
        selected
          ? "border-aubergine bg-white ring-2 ring-marigold/60 shadow-sm"
          : "border-slate-300 bg-white/85 hover:border-aubergine/50 hover:bg-white"
      }`}
    >
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="font-semibold text-slate-900">{item.customer_name}</span>
        <span className="rounded-md bg-marigold/25 px-2 py-0.5 text-xs font-bold text-aubergine">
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
        <span className="text-slate-600">
          {item.customer_plan} · ${item.deal_value.toLocaleString()}
        </span>
      </div>
      <p className="line-clamp-2 text-xs text-slate-600">"{item.quote}"</p>
    </button>
  );
}
