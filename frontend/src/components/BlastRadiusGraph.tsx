import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import type { CaseListItem, ChangeRecord } from "../types";

interface BlastRadiusGraphProps {
  change: ChangeRecord;
  cases: CaseListItem[];
  memoryEnabled: boolean;
}

const VERDICT_FILL: Record<string, string> = {
  affected: "#be123c",
  unsure: "#b89a5a",
  unaffected: "#047857",
};

export function BlastRadiusGraph({ change, cases, memoryEnabled }: BlastRadiusGraphProps) {
  const navigate = useNavigate();
  const [hoveredId, setHoveredId] = useState<number | null>(null);

  const visibleCases = useMemo(() => (memoryEnabled ? cases.slice(0, 18) : []), [cases, memoryEnabled]);
  const hovered = useMemo(
    () => visibleCases.find((c) => c.id === hoveredId) || null,
    [visibleCases, hoveredId]
  );

  const cx = 360;
  const cy = 175;

  const nodes = useMemo(() => {
    const count = visibleCases.length;
    if (count === 0) return [];
    const maxDeal = Math.max(...visibleCases.map((c) => c.deal_value), 1);
    return visibleCases.map((item, idx) => {
      const angle = (idx / count) * Math.PI * 2 - Math.PI / 2;
      // Higher risk sits closer to the policy epicenter
      const riskRatio = Math.max(0.2, Math.min(1, item.risk_score / 100));
      const rx = 250 - riskRatio * 95;
      const ry = 138 - riskRatio * 48;
      const x = cx + Math.cos(angle) * rx;
      const y = cy + Math.sin(angle) * ry;
      const r = 7 + (item.deal_value / maxDeal) * 10;
      const urgent =
        item.renewal_date !== null &&
        (new Date(item.renewal_date).getTime() - Date.now()) / (1000 * 60 * 60 * 24) <= 60;
      return { item, x, y, r, urgent };
    });
  }, [visibleCases]);

  return (
    <div className="rounded-sm border border-gold/55 bg-[#fcfaf6] p-4 shadow-[4px_4px_0px_rgba(14,29,97,0.1)]">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-gold/30 pb-2.5">
        <div>
          <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-gold">
            Interactive Impact Topology
          </div>
          <h3 className="font-serif text-lg font-bold text-navy">
            Promise Blast-Radius Map — {change.policy_key} (v{change.old_version} → v{change.new_version})
          </h3>
        </div>
        <div className="flex flex-wrap items-center gap-3 font-mono text-[10px] uppercase text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#be123c]" /> Affected
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-gold" /> Unsure
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-[#047857]" /> Unaffected
          </span>
          <span className="text-slate-400">| Node size = Deal Value</span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="relative overflow-hidden rounded-sm border border-gold/35 bg-sand/35 lg:col-span-2">
          <svg viewBox="0 0 720 350" className="h-auto w-full select-none">
            {/* Concentric risk rings */}
            <ellipse cx={cx} cy={cy} rx="255" ry="142" fill="none" stroke="#b89a5a" strokeOpacity="0.22" strokeDasharray="4 4" />
            <ellipse cx={cx} cy={cy} rx="165" ry="92" fill="none" stroke="#0e1d61" strokeOpacity="0.16" strokeDasharray="3 4" />

            {/* Filaments from policy epicenter to each customer promise */}
            {nodes.map(({ item, x, y }) => {
              const isHot = hoveredId === item.id;
              const stroke = VERDICT_FILL[item.verdict] || "#0e1d61";
              const midX = (cx + x) / 2;
              const midY = (cy + y) / 2 - 14;
              return (
                <path
                  key={`edge-${item.id}`}
                  d={`M ${cx} ${cy} Q ${midX} ${midY} ${x} ${y}`}
                  fill="none"
                  stroke={stroke}
                  strokeWidth={isHot ? 2.4 : 1.2}
                  strokeOpacity={isHot ? 0.95 : 0.45}
                />
              );
            })}

            {/* Customer promise nodes */}
            {nodes.map(({ item, x, y, r, urgent }) => {
              const fill = VERDICT_FILL[item.verdict] || "#0e1d61";
              const isHot = hoveredId === item.id;
              return (
                <g
                  key={`node-${item.id}`}
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredId(item.id)}
                  onMouseLeave={() => setHoveredId(null)}
                  onClick={() => navigate(`/cases?change=${change.id}`)}
                >
                  {urgent && item.verdict === "affected" && (
                    <circle
                      cx={x}
                      cy={y}
                      r={r + 5}
                      fill="none"
                      stroke="#b89a5a"
                      strokeWidth="1.5"
                      strokeOpacity="0.85"
                    />
                  )}
                  <circle
                    cx={x}
                    cy={y}
                    r={isHot ? r + 2 : r}
                    fill={fill}
                    stroke="#fcfaf6"
                    strokeWidth="2"
                  />
                  <text
                    x={x}
                    y={y + r + 11}
                    textAnchor="middle"
                    className="fill-navy font-mono text-[9px] font-semibold"
                  >
                    {item.customer_name.split(" ")[0]}
                  </text>
                </g>
              );
            })}

            {/* Center policy change epicenter */}
            <g>
              <circle cx={cx} cy={cy} r="36" fill="#0e1d61" stroke="#b89a5a" strokeWidth="3" />
              <text
                x={cx}
                y={cy - 4}
                textAnchor="middle"
                className="fill-gold font-mono text-[9px] font-bold uppercase tracking-wider"
              >
                POLICY
              </text>
              <text
                x={cx}
                y={cy + 10}
                textAnchor="middle"
                className="fill-white font-serif text-[11px] font-bold"
              >
                v{change.old_version} → v{change.new_version}
              </text>
            </g>

            {!memoryEnabled && (
              <text
                x={cx}
                y={cy + 72}
                textAnchor="middle"
                className="fill-navy font-mono text-[11px] font-semibold"
              >
                MEMORY OFF — 0 HISTORICAL PROMISES VISIBLE
              </text>
            )}
          </svg>
        </div>

        <div className="flex flex-col justify-between rounded-sm border border-gold/40 bg-white p-3.5 text-xs">
          {hovered ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between border-b border-gold/25 pb-2">
                <span className="font-serif text-base font-bold text-navy">{hovered.customer_name}</span>
                <span className="tabular-nums rounded-sm bg-navy px-2 py-0.5 font-mono text-[11px] font-bold text-gold">
                  Risk {hovered.risk_score.toFixed(1)}
                </span>
              </div>
              <div className="font-mono text-[11px] text-slate-600">
                {hovered.customer_plan} · ${hovered.deal_value.toLocaleString()} ·{" "}
                <strong className="uppercase text-navy">{hovered.verdict}</strong>
              </div>
              <blockquote className="border-l-2 border-gold pl-2.5 font-serif italic text-slate-700">
                "{hovered.quote}"
              </blockquote>
              <p className="text-slate-600">{hovered.reason}</p>
            </div>
          ) : (
            <div className="space-y-2 text-slate-600">
              <div className="font-mono text-[10px] font-semibold uppercase tracking-widest text-navy">
                Inspector Ready
              </div>
              <p>
                {memoryEnabled
                  ? `Showing ${visibleCases.length} recalled promise nodes. Hover any node to inspect the verbatim quote and deal exposure; click to open its remediation case.`
                  : "Toggle Hindsight Memory ON above to reveal the hidden customer promise network."}
              </p>
            </div>
          )}

          <button
            type="button"
            onClick={() => navigate(`/cases?change=${change.id}`)}
            className="mt-4 w-full rounded-sm bg-navy py-2 font-mono text-[11px] font-semibold uppercase tracking-wider text-white shadow-[2px_2px_0px_#b89a5a] transition hover:bg-navy/95"
          >
            Open Remediation Queue ({cases.length})
          </button>
        </div>
      </div>
    </div>
  );
}
