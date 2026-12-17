import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { api } from "./api";
import { Cases } from "./pages/Cases";
import { Change } from "./pages/Change";
import { Chat } from "./pages/Chat";
import { Eval } from "./pages/Eval";
import { Memory } from "./pages/Memory";
import type { HealthStatus } from "./types";

const NAV_ITEMS = [
  { to: "/", label: "Chat" },
  { to: "/changes", label: "Policy Changes" },
  { to: "/cases", label: "Cases" },
  { to: "/memory", label: "Memory" },
  { to: "/eval", label: "Eval" },
];

function StatusPill({ label, status }: { label: string; status?: string }) {
  const isOk = status === "ok";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
        isOk
          ? "border-emerald-300/80 bg-emerald-50/90 text-emerald-900"
          : "border-gold/60 bg-gold/15 text-navy"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${
          isOk ? "bg-emerald-600" : "bg-gold"
        }`}
      />
      <span>
        {label}: <strong className="font-semibold">{status ?? "..."}</strong>
      </span>
    </span>
  );
}

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <BrowserRouter>
      <div className="min-h-screen text-slate-800">
        <header className="sticky top-0 z-20 border-b border-gold/40 bg-white/90 shadow-sm backdrop-blur-md">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-3">
            <div className="flex items-center gap-7">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-navy text-xs font-serif font-bold text-gold shadow-sm">
                  R
                </span>
                <div className="leading-tight">
                  <span className="font-serif text-xl font-bold tracking-tight text-navy">
                    Retract
                  </span>
                  <span className="hidden text-[10px] font-medium uppercase tracking-widest text-gold sm:block">
                    Promise Remediation
                  </span>
                </div>
              </div>
              <nav className="flex flex-wrap gap-1">
                {NAV_ITEMS.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) =>
                      `rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                        isActive
                          ? "bg-navy text-white shadow-sm"
                          : "text-slate-700 hover:bg-sand/70 hover:text-navy"
                      }`
                    }
                  >
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>

            <div className="flex items-center gap-2">
              <StatusPill label="DB" status={health?.db} />
              <StatusPill label="Hindsight" status={health?.hindsight} />
              <StatusPill label="LLM" status={health?.llm} />
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-5 py-7">
          <Routes>
            <Route path="/" element={<Chat />} />
            <Route path="/changes" element={<Change />} />
            <Route path="/cases" element={<Cases />} />
            <Route path="/memory" element={<Memory />} />
            <Route path="/eval" element={<Eval />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
