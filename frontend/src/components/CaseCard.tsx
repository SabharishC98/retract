import type { CaseListItem } from "../types";

interface CaseCardProps {
  item: CaseListItem;
  selected: boolean;
  onSelect: () => void;
}

const VERDICT_STYLES: Record<string, string> = {
  affected: "bg-rose-50 text-rose-800 border-rose-300",
  unsure: "bg-gold/20 text-navy border-gold/60",
  unaffected: "bg-emerald-50 text-emerald-800 border-emerald-300",
};

const STATUS_STYLES: Record<string, string> = {
  open: "bg-sand text-slate-700",
  approved: "bg-navy/10 text-navy",
  rejected: "bg-slate-200 text-slate-500 line-through",
  sent: "bg-emerald-100 text-emerald-900",
};

export function CaseCard({ item, selected, onSelect }: CaseCardProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`w-full rounded-sm border p-3.5 text-left transition ${
        selected
          ? "border-navy border-l-4 bg-[#fbfaf5] shadow-[3px_3px_0px_#1d271f]"
          : "border-gold/40 bg-[#fbfaf5]/85 hover:border-navy/50 hover:bg-[#fbfaf5]"
      }`}
    >
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="font-serif text-base font-bold text-navy">{item.customer_name}</span>
        <span className="tabular-nums rounded-sm border border-gold/60 bg-gold/20 px-2 py-0.5 font-mono text-[11px] font-bold text-navy">
          {item.risk_score.toFixed(1)}
        </span>
      </div>
      <div className="mb-2 flex flex-wrap items-center gap-1.5 text-[11px]">
        <span className={`rounded-sm border px-1.5 py-0.5 font-mono uppercase ${VERDICT_STYLES[item.verdict] || ""}`}>
          {item.verdict}
        </span>
        <span className={`rounded-sm px-1.5 py-0.5 font-mono uppercase ${STATUS_STYLES[item.status] || ""}`}>
          {item.status}
        </span>
        <span className="tabular-nums font-mono text-slate-600">
          {item.customer_plan} · ${item.deal_value.toLocaleString()}
        </span>
      </div>
      <p className="line-clamp-2 font-serif text-xs italic text-slate-600">"{item.quote}"</p>
    </button>
  );
}
