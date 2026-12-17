import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Compass } from "lucide-react";
import { api } from "./api";
import { GuidedDemo } from "./components/GuidedDemo";
import {
  CasesOutlineIcon,
  ChangeOutlineIcon,
  ChatOutlineIcon,
  EvalOutlineIcon,
  MemoryOutlineIcon,
} from "./components/ThemeIcons";
import { Cases } from "./pages/Cases";
import { Change } from "./pages/Change";
import { Chat } from "./pages/Chat";
import { Eval } from "./pages/Eval";
import { Memory } from "./pages/Memory";
import type { HealthStatus } from "./types";

const NAV_ITEMS = [
  { to: "/", label: "Support Chat", sub: "Capture promises", Icon: ChatOutlineIcon },
  { to: "/changes", label: "Policy Changes", sub: "Analyze exposure", Icon: ChangeOutlineIcon },
  { to: "/cases", label: "Cases", sub: "Review & retract", Icon: CasesOutlineIcon },
  { to: "/memory", label: "Memory Bank", sub: "Inspect Hindsight", Icon: MemoryOutlineIcon },
  { to: "/eval", label: "Evaluation", sub: "Benchmark & learn", Icon: EvalOutlineIcon },
];

function StatusRow({ label, status }: { label: string; status?: string }) {
  const isOk = status === "ok";
  return (
    <div className="flex items-center justify-between py-1 text-[11px]">
      <span className="font-mono uppercase tracking-wider text-slate-500">{label}</span>
      <span className="inline-flex items-center gap-1.5 font-mono font-semibold text-navy">
        <span className={`h-1.5 w-1.5 rounded-full ${isOk ? "bg-emerald-600 animate-pulse" : "bg-gold"}`} />
        {status ?? "..."}
      </span>
    </div>
  );
}

function TopRibbon({ demoOpen, onToggleDemo }: { demoOpen: boolean; onToggleDemo: () => void }) {
  const { pathname } = useLocation();
  const active = NAV_ITEMS.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to))) || NAV_ITEMS[0];
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gold/40 bg-[#f7f3eb]/90 px-4 py-2.5 backdrop-blur sm:px-6">
      <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-navy/80">
        <span className="font-semibold text-navy">{active.label}</span>
        <span className="hidden text-slate-400 sm:inline">/ {active.sub}</span>
      </div>
      <div className="flex items-center gap-3">
        <span className="hidden font-mono text-[10px] uppercase tracking-widest text-slate-500 lg:inline">
          Promise Audit &amp; Remediation Ledger
        </span>
        <button
          type="button"
          onClick={onToggleDemo}
          className={`inline-flex items-center gap-1.5 rounded-sm border px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-wider transition ${
            demoOpen
              ? "border-navy bg-navy text-gold"
              : "border-gold bg-gold/20 text-navy hover:bg-gold/35"
          }`}
        >
          <Compass className="h-3.5 w-3.5" />
          {demoOpen ? "Hide Guided Demo" : "Start Guided Demo"}
        </button>
      </div>
    </div>
  );
}

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [demoOpen, setDemoOpen] = useState<boolean>(false);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <BrowserRouter>
      <div className="flex min-h-screen flex-col text-slate-800 md:flex-row">
        <aside className="flex w-full shrink-0 flex-col justify-between border-b border-gold/45 bg-[#f7f3eb] md:w-64 md:border-b-0 md:border-r">
          <div>
            <div className="border-b border-gold/35 px-5 py-5">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center border-2 border-navy bg-navy font-serif text-lg font-bold text-gold shadow-[2px_2px_0px_#b89a5a]">
                  R
                </div>
                <div>
                  <div className="font-serif text-2xl font-bold leading-none tracking-tight text-navy">
                    Retract
                  </div>
                  <div className="mt-1 font-mono text-[9px] font-semibold uppercase tracking-[0.2em] text-gold">
                    Audit Workbench
                  </div>
                </div>
              </div>
            </div>

            <nav className="flex gap-1 overflow-x-auto p-3 md:flex-col md:gap-1.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.Icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) =>
                      `group flex shrink-0 items-center gap-3 rounded-sm border px-3 py-2.5 transition ${
                        isActive
                          ? "border-navy bg-navy text-white shadow-[3px_3px_0px_#b89a5a]"
                          : "border-transparent text-slate-700 hover:translate-x-0.5 hover:border-gold/50 hover:bg-sand/60 hover:text-navy"
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <div
                          className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-sm border ${
                            isActive
                              ? "border-gold/60 bg-navy"
                              : "border-gold/40 bg-white"
                          }`}
                        >
                          <Icon active={isActive} className="h-4 w-4" />
                        </div>
                        <div className="leading-tight">
                          <div className="text-sm font-semibold">{item.label}</div>
                          <div
                            className={`hidden text-[11px] md:block ${
                              isActive ? "text-sand/80" : "text-slate-500"
                            }`}
                          >
                            {item.sub}
                          </div>
                        </div>
                      </>
                    )}
                  </NavLink>
                );
              })}
            </nav>
          </div>

          <div className="hidden border-t border-gold/35 px-5 py-4 md:block">
            <div className="mb-2 font-mono text-[10px] font-semibold uppercase tracking-widest text-navy/70">
              System Telemetry
            </div>
            <StatusRow label="SQLite" status={health?.db} />
            <StatusRow label="Hindsight" status={health?.hindsight} />
            <StatusRow label="Groq LLM" status={health?.llm} />
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <TopRibbon demoOpen={demoOpen} onToggleDemo={() => setDemoOpen((v) => !v)} />
          <GuidedDemo open={demoOpen} onClose={() => setDemoOpen(false)} />
          <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-5 md:px-8">
            <Routes>
              <Route path="/" element={<Chat />} />
              <Route path="/changes" element={<Change />} />
              <Route path="/cases" element={<Cases />} />
              <Route path="/memory" element={<Memory />} />
              <Route path="/eval" element={<Eval />} />
            </Routes>
          </main>
        </div>
      </div>
    </BrowserRouter>
  );
}

export default App;
