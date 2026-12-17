import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, CheckCircle2, Compass, X } from "lucide-react";

interface DemoStep {
  title: string;
  route: string;
  routeLabel: string;
  summary: string;
  actionHint: string;
}

const DEMO_STEPS: DemoStep[] = [
  {
    title: "Capture Promise",
    route: "/",
    routeLabel: "Open Support Chat",
    summary:
      "Select a synthetic Pro customer (e.g. Acme Corp or Kestrel AI), keep Memory ON, and ask about SAML SSO. Retract extracts only verbatim agent quotes and retains kind:promise in Hindsight.",
    actionHint: "Explicit confirmation: click Send in Support Chat.",
  },
  {
    title: "Change Policy",
    route: "/changes",
    routeLabel: "Open Policy Changes",
    summary:
      "Select sso-policy, review the current active version, and draft a restriction (e.g. SAML SSO moved to Enterprise only) with an effective date.",
    actionHint: "Explicit confirmation: click Publish Change (never auto-published).",
  },
  {
    title: "Recall Evidence",
    route: "/changes",
    routeLabel: "Analyze on Policy Changes",
    summary:
      "Run Analyze (Memory ON) to execute targeted + broad Hindsight recall passes, cross-policy subject check, SQLite hydration, and risk ranking.",
    actionHint: "Explicit confirmation: click Analyze (Memory ON) on the published change.",
  },
  {
    title: "Review Case",
    route: "/cases",
    routeLabel: "Open Cases",
    summary:
      "Select an affected case to inspect its Evidence Timeline, verbatim agent quote, historical policy version, and remediation draft.",
    actionHint: "Inspect the draft and edit if needed before any decision.",
  },
  {
    title: "Retain Decision",
    route: "/cases",
    routeLabel: "Approve or Reject Case",
    summary:
      "Enter your reviewer name and reasoning, then explicitly Approve or Reject. Retract retains decision:{case_id} in Hindsight for future precedent.",
    actionHint: "Explicit confirmation: click Approve or Reject (never auto-approved).",
  },
  {
    title: "Reflect on New Case",
    route: "/memory",
    routeLabel: "Open Memory Learning Lab",
    summary:
      "Open Memory Bank → Memory Learning Lab to inspect Hindsight Reflect on a comparable case before and after retaining human precedent, with cited decision IDs.",
    actionHint: "Compare baseline vs post-retention recommendations live.",
  },
];

export function GuidedDemo({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [stepIdx, setStepIdx] = useState<number>(0);
  const navigate = useNavigate();

  if (!open) return null;
  const step = DEMO_STEPS[stepIdx];

  return (
    <div
      role="region"
      aria-label="Guided Judge Demo"
      className="border-b border-gold bg-[#fbfaf5] px-4 py-3 shadow-sm sm:px-6"
    >
      <div className="mx-auto max-w-7xl space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-gold" />
            <span className="font-mono text-[11px] font-bold uppercase tracking-widest text-navy">
              Guided Demo · Step {stepIdx + 1} of {DEMO_STEPS.length}: {step.title}
            </span>
          </div>
          <button
            type="button"
            aria-label="Close guided demo"
            onClick={onClose}
            className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-0.5 font-mono text-[10px] uppercase text-slate-600 hover:border-navy hover:text-navy"
          >
            <X className="h-3 w-3" /> Close
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {DEMO_STEPS.map((s, idx) => (
            <button
              key={s.title}
              type="button"
              onClick={() => {
                setStepIdx(idx);
                navigate(s.route);
              }}
              className={`inline-flex items-center gap-1 rounded-sm border px-2 py-1 font-mono text-[10px] uppercase transition ${
                idx === stepIdx
                  ? "border-navy bg-navy text-white"
                  : idx < stepIdx
                  ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                  : "border-gold/40 bg-white text-slate-600 hover:border-navy"
              }`}
            >
              {idx < stepIdx && <CheckCircle2 className="h-3 w-3" />}
              {idx + 1}. {s.title}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-gold/40 bg-white p-3 text-xs">
          <div className="max-w-3xl space-y-1">
            <p className="text-slate-800">{step.summary}</p>
            <p className="font-mono text-[11px] text-navy">{step.actionHint}</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate(step.route)}
              className="inline-flex items-center gap-1 rounded bg-navy px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy/90"
            >
              {step.routeLabel}
            </button>
            {stepIdx < DEMO_STEPS.length - 1 && (
              <button
                type="button"
                onClick={() => {
                  const next = stepIdx + 1;
                  setStepIdx(next);
                  navigate(DEMO_STEPS[next].route);
                }}
                className="inline-flex items-center gap-1 rounded border border-gold bg-gold/20 px-3 py-1.5 text-xs font-bold text-navy hover:bg-gold/30"
              >
                Next Step <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
