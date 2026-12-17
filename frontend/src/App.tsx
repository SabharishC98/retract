import { useEffect, useState } from "react";
import {
  ArrowDownRight,
  AudioLines,
  Command,
  FileClock,
  MessageSquareText,
  ScanSearch,
  ShieldCheck,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { api } from "./api";
import { Cases } from "./pages/Cases";
import { Change } from "./pages/Change";
import { Chat } from "./pages/Chat";
import { Eval } from "./pages/Eval";
import { Memory } from "./pages/Memory";
import type { HealthStatus } from "./types";

const NAV_ITEMS: { to: string; step: string; label: string; sub: string; icon: LucideIcon }[] = [
  { to: "/", step: "01", label: "Support inbox", sub: "Capture the promise", icon: MessageSquareText },
  { to: "/changes", step: "02", label: "Policy shifts", sub: "Find the fallout", icon: ArrowDownRight },
  { to: "/cases", step: "03", label: "Review cases", sub: "Make it right", icon: ShieldCheck },
  { to: "/memory", step: "04", label: "Precedent", sub: "Search what we know", icon: FileClock },
  { to: "/eval", step: "05", label: "Field notes", sub: "Measure what learns", icon: AudioLines },
];

const PAGE_COPY: Record<string, { eyebrow: string; title: string; description: string }> = {
  "/": {
    eyebrow: "01 / The record begins here",
    title: "What did we promise?",
    description: "A policy is only as reliable as the answers customers were already given.",
  },
  "/changes": {
    eyebrow: "02 / Policy change monitor",
    title: "Change the terms. Find the people.",
    description: "Trace a policy shift back to the exact customer promise it puts at risk.",
  },
  "/cases": {
    eyebrow: "03 / Human review desk",
    title: "Make the promise right.",
    description: "Every case comes with its source, its risk, and a human decision to make.",
  },
  "/memory": {
    eyebrow: "04 / Decision archive",
    title: "Precedent, not guesswork.",
    description: "Look back through the promises, policy notes, and decisions worth remembering.",
  },
  "/eval": {
    eyebrow: "05 / Method & measurement",
    title: "Does remembering help?",
    description: "A clear-eyed comparison of recalled precedent, plain search, and no memory.",
  },
};

function StatusRow({ label, status }: { label: string; status?: string }) {
  const isOk = status === "ok";
  return (
    <div className="flex items-center justify-between py-1.5 text-[11px]">
      <span className="font-mono uppercase tracking-[0.12em] text-white/40">{label}</span>
      <span className="inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wider text-white/75">
        <span className={`h-1.5 w-1.5 rounded-full ${isOk ? "bg-[#789575]" : "bg-[#e18d70]"}`} />
        {status ?? "checking"}
      </span>
    </div>
  );
}

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);
  if (!open) return null;
  const filtered = NAV_ITEMS.filter((item) =>
    `${item.label} ${item.sub}`.toLowerCase().includes(query.toLowerCase())
  );
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-[#151b17]/55 p-4 pt-[14vh] backdrop-blur-sm" onClick={onClose}>
      <div className="w-full max-w-lg overflow-hidden rounded-lg border border-white/50 bg-[#faf9f4] shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-3 border-b border-[#454e46]/10 px-4 py-4">
          <ScanSearch className="h-4 w-4 text-[#789575]" />
          <input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Find a workspace…" className="w-full bg-transparent text-sm text-[#1d271f] placeholder:text-[#89928b] focus:outline-none" />
          <kbd className="rounded border border-[#454e46]/15 px-1.5 py-0.5 font-mono text-[10px] text-[#68746d]">ESC</kbd>
        </div>
        <div className="p-2">
          <div className="px-2 pb-1 pt-1 font-mono text-[9px] uppercase tracking-[0.18em] text-[#89928b]">Your workspace</div>
          {filtered.map((item) => {
            const Icon = item.icon;
            return (
              <button key={item.to} type="button" onClick={() => { navigate(item.to); onClose(); }} className="flex w-full items-center gap-3 rounded-md px-2.5 py-3 text-left transition hover:bg-[#eef0e6]">
                <Icon className="h-4 w-4 text-[#789575]" />
                <span className="min-w-0 flex-1"><span className="block text-sm font-semibold text-[#1d271f]">{item.label}</span><span className="text-xs text-[#737b73]">{item.sub}</span></span>
                <span className="font-mono text-[10px] text-[#9aa097]">{item.step}</span>
              </button>
            );
          })}
          {filtered.length === 0 && <p className="px-3 py-5 text-sm text-[#737b73]">No matching workspace.</p>}
        </div>
        <div className="flex items-center justify-between border-t border-[#454e46]/10 bg-[#f2f1e9] px-4 py-2.5 font-mono text-[9px] uppercase tracking-wider text-[#7f887f]"><span>Navigate with confidence</span><span>↑ ↓ &nbsp; enter</span></div>
      </div>
    </div>
  );
}

function Workspace() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [cmdOpen, setCmdOpen] = useState(false);
  const { pathname } = useLocation();
  const active = NAV_ITEMS.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to))) || NAV_ITEMS[0];
  const page = PAGE_COPY[active.to];

  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)); }, []);
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setCmdOpen((v) => !v); }
      if (e.key === "Escape") setCmdOpen(false);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="min-h-screen bg-[#f4f2eb] text-[#252d28] md:flex">
      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />
      <aside className="flex shrink-0 flex-col bg-[#1d271f] text-white md:min-h-screen md:w-[252px]">
        <div className="flex items-center justify-between border-b border-white/[0.09] px-5 py-[19px] md:px-6 md:py-7">
          <NavLink to="/" className="group flex items-center gap-3" aria-label="Retract home">
            <div className="relative flex h-10 w-10 items-center justify-center overflow-hidden rounded-full border border-[#789575]/60 text-[#789575]">
              <span className="font-serif text-[27px] italic leading-none">r</span>
              <span className="absolute bottom-1.5 right-1.5 h-1.5 w-1.5 rounded-full bg-[#789575]" />
            </div>
            <div><div className="font-serif text-[25px] leading-none tracking-[-0.045em]">retract<span className="text-[#789575]">.</span></div><div className="mt-1.5 font-mono text-[8px] uppercase tracking-[0.19em] text-white/45">Customer trust, kept</div></div>
          </NavLink>
          <button type="button" aria-label="Open search" onClick={() => setCmdOpen(true)} className="rounded border border-white/15 p-2 text-white/65 transition hover:border-[#789575]/50 hover:text-[#789575] md:hidden"><Command className="h-4 w-4" /></button>
        </div>

        <div className="px-5 pb-1 pt-6 md:px-6 md:pt-9">
          <div className="mb-3 hidden font-mono text-[9px] uppercase tracking-[0.2em] text-white/35 md:block">The promise lifecycle</div>
          <nav className="flex gap-1.5 overflow-x-auto pb-3 md:flex-col md:gap-1 md:overflow-visible md:pb-0">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return <NavLink key={item.to} to={item.to} end={item.to === "/"} className={({ isActive }) => `group relative flex shrink-0 items-center gap-3 rounded-md px-3 py-2.5 transition duration-200 md:py-3 ${isActive ? "bg-[#f4f3e8] text-[#1d271f]" : "text-white/70 hover:bg-white/[0.065] hover:text-white"}`}>
                {({ isActive }) => <>
                  <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded ${isActive ? "bg-[#e7eee5] text-[#405644]" : "bg-white/[0.075] text-[#c1cec0] group-hover:bg-white/[0.12]"}`}><Icon className="h-[15px] w-[15px]" strokeWidth={1.7} /></span>
                  <span className="min-w-0"><span className="flex items-center gap-2 whitespace-nowrap text-[12px] font-semibold tracking-[-0.01em]">{item.label}<span className={`font-mono text-[9px] ${isActive ? "text-[#526055]" : "text-white/35"}`}>{item.step}</span></span><span className={`mt-0.5 hidden text-[10px] md:block ${isActive ? "text-[#526055]" : "text-white/40"}`}>{item.sub}</span></span>
                  {isActive && <span className="absolute bottom-2 left-[22px] top-2 hidden w-[2px] rounded bg-[#789575] md:block" />}
                </>}
              </NavLink>;
            })}
          </nav>
        </div>

        <div className="mt-auto hidden border-t border-white/[0.09] px-6 pb-6 pt-5 md:block">
          <div className="mb-2 flex items-center justify-between"><span className="font-mono text-[9px] uppercase tracking-[0.17em] text-white/40">Connections</span><span className="inline-flex items-center gap-1.5 rounded-full bg-[#789575]/10 px-2 py-1 font-mono text-[9px] uppercase tracking-wider text-[#b9cab6]"><span className="h-1 w-1 rounded-full bg-[#789575]" /> Live</span></div>
          <StatusRow label="Records" status={health?.db} />
          <StatusRow label="Recall" status={health?.hindsight} />
          <StatusRow label="Language" status={health?.llm} />
          <button type="button" onClick={() => setCmdOpen(true)} className="mt-5 flex w-full items-center justify-between border-t border-white/[0.09] pt-4 text-left text-[10px] text-white/50 transition hover:text-white"><span>Jump to a workspace</span><kbd className="rounded border border-white/15 px-1.5 py-1 font-mono text-[9px]">⌘ K</kbd></button>
        </div>
        <div className="hidden px-6 pb-5 font-mono text-[8px] uppercase tracking-[0.15em] text-white/25 md:block">A record worth keeping · 2025—26</div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="relative border-b border-[#3e4740]/[0.12] bg-[#faf9f4] px-5 py-5 sm:px-8 md:px-10 md:py-8">
          <div className="absolute bottom-0 left-0 top-0 w-[3px] bg-[#789575]" />
          <div className="mx-auto flex max-w-[1360px] items-end justify-between gap-6">
            <div className="min-w-0"><div className="mb-2 flex items-center gap-2 font-mono text-[9px] uppercase tracking-[0.17em] text-[#718076]"><span>{page.eyebrow}</span><span className="hidden text-[#bbc0b5] sm:inline">/</span><span className="hidden text-[#a26c51] sm:inline">Trust operations</span></div><h1 className="font-serif text-[32px] leading-[1.04] tracking-[-0.045em] text-[#1d271f] sm:text-[41px]">{page.title}</h1><p className="mt-2.5 max-w-[610px] text-[12px] leading-5 text-[#69746b] sm:text-[13px]">{page.description}</p></div>
            <button type="button" onClick={() => setCmdOpen(true)} className="mb-1 hidden shrink-0 items-center gap-2.5 rounded-md border border-[#4a584d]/15 bg-white/70 px-3 py-2.5 text-left text-[11px] text-[#58665d] transition hover:border-[#4a584d]/35 hover:bg-white lg:flex"><Command className="h-3.5 w-3.5 text-[#4c684e]" /><span>Quick jump</span><kbd className="ml-1 rounded border border-[#454e46]/10 bg-[#f3f3eb] px-1.5 py-1 font-mono text-[9px]">⌘ K</kbd></button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-5 sm:px-7 sm:py-7 md:px-10 md:py-9"><Routes>
          <Route path="/" element={<Chat />} />
          <Route path="/changes" element={<Change />} />
          <Route path="/cases" element={<Cases />} />
          <Route path="/memory" element={<Memory />} />
          <Route path="/eval" element={<Eval />} />
        </Routes></main>
        <footer className="flex items-center justify-between border-t border-[#3e4740]/10 px-5 py-3 font-mono text-[8px] uppercase tracking-[0.14em] text-[#92968b] sm:px-8 md:px-10"><span>Promise operations <span className="px-1.5 text-[#c0c4b8]">/</span> human judgment stays in the loop</span><span className="hidden sm:inline">RETRACT · TRUST LEDGER</span></footer>
      </div>
    </div>
  );
}

export function App() {
  return <BrowserRouter><Workspace /></BrowserRouter>;
}

export default App;
