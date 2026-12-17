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
    <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
        {title} ({hits.length})
      </h4>
      {hits.length === 0 ? (
        <p className="text-xs text-slate-500">{emptyText}</p>
      ) : (
        <ul className="space-y-2">
          {hits.map((hit) => (
            <li
              key={hit.document_id}
              className="rounded border border-slate-800 bg-slate-950/70 p-2 text-xs"
            >
              <div className="mb-1 flex flex-wrap items-center justify-between gap-1">
                <code className="text-[11px] text-indigo-300">{hit.document_id}</code>
                <div className="flex flex-wrap gap-1">
                  {hit.tags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <p className="text-slate-300">{hit.text}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
