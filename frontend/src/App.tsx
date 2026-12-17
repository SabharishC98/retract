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
      <div className="min-h-screen bg-mist text-slate-800">
        <header className="border-b border-slate-300 bg-white/90 backdrop-blur">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3">
            <div className="flex items-center gap-6">
              <div className="flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-full bg-marigold ring-2 ring-aubergine" />
                <span className="text-lg font-bold tracking-tight text-aubergine">
                  Retract
                </span>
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
                          ? "bg-aubergine text-white shadow-sm"
                          : "text-slate-700 hover:bg-mist hover:text-aubergine"
                      }`
                    }
                  >
                    {item.label}
                  </NavLink>
                ))}
              </nav>
            </div>

            <div className="flex items-center gap-2 text-xs font-medium">
              <span
                className={`rounded-full border px-2.5 py-0.5 ${
                  health?.db === "ok"
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : "border-slate-300 bg-mist text-slate-600"
                }`}
              >
                DB: {health?.db ?? "..."}
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 ${
                  health?.hindsight === "ok"
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : "border-marigold/60 bg-marigold/15 text-aubergine"
                }`}
              >
                Hindsight: {health?.hindsight ?? "..."}
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 ${
                  health?.llm === "ok"
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : "border-marigold/60 bg-marigold/15 text-aubergine"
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
