import type { Timeline as TimelineData } from "../types";

interface TimelineProps {
  timeline: TimelineData | null;
}

export function Timeline({ timeline }: TimelineProps) {
  if (!timeline) {
    return (
      <div className="rounded-xl border border-slate-300 bg-white p-4 text-xs text-slate-500 shadow-sm">
        Select a customer to view their timeline.
      </div>
    );
  }

  return (
    <div className="space-y-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 pb-2">
        <div>
          <h3 className="text-sm font-semibold text-aubergine">{timeline.customer.name}</h3>
          <p className="text-xs text-slate-600">
            {timeline.customer.plan} · ${timeline.customer.deal_value.toLocaleString()}
            {timeline.customer.renewal_date ? ` · Renews ${timeline.customer.renewal_date}` : ""}
          </p>
        </div>
        <span className="rounded bg-mist px-2 py-0.5 text-xs font-medium text-slate-700">
          {timeline.promises.length} promises · {timeline.cases.length} cases
        </span>
      </div>

      {timeline.promises.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Captured Promises
          </h4>
          <ul className="space-y-1.5">
            {timeline.promises.map((p) => (
              <li
                key={p.id}
                className="rounded-lg border border-slate-200 bg-mist/45 p-2 text-xs"
              >
                <div className="flex items-center justify-between text-[11px] font-medium text-aubergine">
                  <span>
                    {p.policy_key} v{p.policy_version} · {p.status}
                  </span>
                  <span>{p.conditional ? "conditional" : "unconditional"}</span>
                </div>
                <p className="mt-0.5 text-slate-800">{p.claim}</p>
                <p className="mt-0.5 italic text-slate-600">"{p.quote}"</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
