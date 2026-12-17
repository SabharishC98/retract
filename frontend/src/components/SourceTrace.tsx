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
    <div className="rounded-xl border border-slate-300 bg-white p-3.5 shadow-sm">
      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-aubergine">
        {title} ({hits.length})
      </h4>
      {hits.length === 0 ? (
        <p className="text-xs text-slate-500">{emptyText}</p>
      ) : (
        <ul className="space-y-2">
          {hits.map((hit) => (
            <li
              key={hit.document_id}
              className="rounded-lg border border-slate-200 bg-mist/45 p-2.5 text-xs"
            >
              <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                <code className="font-medium text-[11px] text-aubergine">{hit.document_id}</code>
                <div className="flex flex-wrap gap-1">
                  {hit.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-700 border border-slate-200"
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
