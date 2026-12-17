import type { Hit } from "../types";

interface SourceTraceProps {
  hits: Hit[];
  title?: string;
  emptyText?: string;
}

export function SourceTrace({
  hits,
  title = "Hindsight Source Trace",
  emptyText = "No recalled sources.",
}: SourceTraceProps) {
  return (
    <div className="rounded-sm border border-gold/45 bg-[#fcfaf6] p-3.5">
      <h4 className="mb-2 border-b border-gold/25 pb-1.5 font-mono text-[11px] font-semibold uppercase tracking-widest text-navy">
        {title} [{hits.length}]
      </h4>
      {hits.length === 0 ? (
        <p className="text-xs text-slate-500">{emptyText}</p>
      ) : (
        <ul className="space-y-2">
          {hits.map((hit) => (
            <li
              key={hit.document_id}
              className="rounded-sm border border-slate-200 bg-sand/40 p-2.5 text-xs"
            >
              <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                <code className="font-mono text-[11px] font-semibold text-navy">{hit.document_id}</code>
                <div className="flex flex-wrap gap-1">
                  {hit.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-sm border border-gold/40 bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-700"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <p className="text-slate-700">{hit.text}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
