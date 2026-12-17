import type { CaseListItem } from "../types";

interface CaseCardProps {
  item: CaseListItem;
  selected: boolean;
  onSelect: () => void;
}

const VERDICT_STYLES: Record<string, string> = {
  affected: "bg-rose-50 text-rose-800 border-rose-200",
  unsure: "bg-gold/20 text-navy border-gold/50",
  unaffected: "bg-emerald-50 text-emerald-800 border-emerald-200",
};

const STATUS_STYLES: Record<string, string> = {
  open: "bg-sand/70 text-slate-700",
  approved: "bg-navy/10 text-navy",
  rejected: "bg-slate-200 text-slate-500 line-through",
  sent: "bg-emerald-100 text-emerald-900",
};

export function CaseCard({ item, selected, onSelect }: CaseCardProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-xl border p-3.5 text-left transition ${
        selected
          ? "border-navy border-l-4 bg-white ring-2 ring-gold/50 shadow-md"
          : "border-slate-300/90 bg-white/85 hover:border-gold hover:bg-white hover:shadow-sm"
      }`}
    >
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="font-serif text-base font-semibold text-navy">{item.customer_name}</span>
        <span className="tabular-nums rounded-md bg-gold/25 px-2 py-0.5 font-mono text-[11px] font-bold text-navy">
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
        <span className="tabular-nums text-slate-600">
          {item.customer_plan} · ${item.deal_value.toLocaleString()}
        </span>
      </div>
      <p className="line-clamp-2 text-xs italic text-slate-600">"{item.quote}"</p>
    </button>
  );
}
