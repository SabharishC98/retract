import { useEffect, useState } from "react";
import { Command } from "lucide-react";
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api";
import { Cases } from "./pages/Cases";
import { Change } from "./pages/Change";
import { Chat } from "./pages/Chat";
import { Eval } from "./pages/Eval";
import { Memory } from "./pages/Memory";
import type { HealthStatus } from "./types";

const NAV_ITEMS = [
  { to: "/", step: "01", label: "Support Chat", sub: "Capture promises" },
  { to: "/changes", step: "02", label: "Policy Changes", sub: "Analyze exposure" },
  { to: "/cases", step: "03", label: "Cases", sub: "Review & retract" },
  { to: "/memory", step: "04", label: "Memory Bank", sub: "Inspect Hindsight" },
  { to: "/eval", step: "05", label: "Evaluation", sub: "Benchmark & learn" },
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

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");

  if (!open) return null;

  const filtered = NAV_ITEMS.filter(
    (item) =>
      item.label.toLowerCase().includes(query.toLowerCase()) ||
      item.sub.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-navy/35 p-4 pt-24 backdrop-blur-xs"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-sm border-2 border-navy bg-[#fcfaf6] shadow-[6px_6px_0px_#b89a5a]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="border-b border-gold/40 p-3">
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to workspace step..."
            className="w-full bg-transparent font-mono text-xs text-navy placeholder:text-slate-400 focus:outline-none"
          />
        </div>
        <div className="divide-y divide-gold/20 p-1">
          {filtered.map((item) => (
            <button
              key={item.to}
              type="button"
              onClick={() => {
                navigate(item.to);
                setQuery("");
                onClose();
              }}
              className="flex w-full items-center justify-between px-3 py-2.5 text-left transition hover:bg-sand/70"
            >
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs font-bold text-gold">{item.step}</span>
                <div>
                  <div className="text-sm font-semibold text-navy">{item.label}</div>
                  <div className="text-[11px] text-slate-500">{item.sub}</div>
                </div>
              </div>
              <span className="font-mono text-[10px] uppercase text-slate-400">Enter</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function TopRibbon({ onOpenCmd }: { onOpenCmd: () => void }) {
  const { pathname } = useLocation();
  const active = NAV_ITEMS.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to))) || NAV_ITEMS[0];
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-gold/40 bg-[#f7f3eb]/90 px-6 py-2.5 backdrop-blur">
      <div className="flex items-center gap-2.5 font-mono text-[11px] uppercase tracking-widest text-navy/80">
        <span className="font-bold text-gold">{active.step}</span>
        <span>//</span>
        <span className="font-semibold text-navy">{active.label}</span>
        <span className="hidden text-slate-400 sm:inline">— {active.sub}</span>
      </div>
      <button
        type="button"
        onClick={onOpenCmd}
        className="inline-flex items-center gap-1.5 rounded-sm border border-gold/50 bg-white px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-navy transition hover:border-navy hover:shadow-[2px_2px_0px_#b89a5a]"
      >
        <Command className="h-3 w-3 text-gold" />
        <span>Quick Jump</span>
        <kbd className="rounded bg-sand px-1 text-[9px] text-slate-600">Ctrl K</kbd>
      </button>
    </div>
  );
}

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [cmdOpen, setCmdOpen] = useState(false);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      } else if (e.key === "Escape") {
        setCmdOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <BrowserRouter>
      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />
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
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `group flex shrink-0 items-start gap-3 rounded-sm border px-3 py-2.5 transition ${
                      isActive
                        ? "border-navy bg-navy text-white shadow-[3px_3px_0px_#b89a5a]"
                        : "border-transparent text-slate-700 hover:translate-x-0.5 hover:border-gold/50 hover:bg-sand/60 hover:text-navy"
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span
                        className={`mt-0.5 font-mono text-[11px] font-bold ${
                          isActive ? "text-gold" : "text-gold"
                        }`}
                      >
                        {item.step}
                      </span>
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
              ))}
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
          <TopRibbon onOpenCmd={() => setCmdOpen(true)} />
          <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-6 md:px-8">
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
