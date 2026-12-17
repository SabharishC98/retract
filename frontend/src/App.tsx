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

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-950 text-slate-100">
        <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3">
            <div className="flex items-center gap-6">
              <span className="text-lg font-bold tracking-tight text-white">
                Retract
              </span>
              <nav className="flex flex-wrap gap-1">
                {NAV_ITEMS.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    className={({ isActive }) =>
                      `rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                        isActive
                          ? "bg-indigo-600 text-white"
                          : "text-slate-300 hover:bg-slate-800 hover:text-white"
                      }`
                    }
                  >
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span
                className={`rounded-full px-2 py-0.5 ${
                  health?.db === "ok"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-slate-800 text-slate-400"
                }`}
              >
                DB: {health?.db ?? "..."}
              </span>
              <span
                className={`rounded-full px-2 py-0.5 ${
                  health?.hindsight === "ok"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                Hindsight: {health?.hindsight ?? "..."}
              </span>
              <span
                className={`rounded-full px-2 py-0.5 ${
                  health?.llm === "ok"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                LLM: {health?.llm ?? "..."}
              </span>
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-6">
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
