import { Brain, BrainCircuit } from "lucide-react";

interface MemoryToggleProps {
  enabled: boolean;
  onChange: (enabled: boolean) => void;
  label?: string;
}

export function MemoryToggle({ enabled, onChange, label = "Hindsight Memory" }: MemoryToggleProps) {
  return (
    <button
      type="button"
      onClick={() => onChange(!enabled)}
      className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm font-medium transition ${
        enabled
          ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25"
          : "border-slate-700 bg-slate-800/80 text-slate-400 hover:bg-slate-800"
      }`}
    >
      {enabled ? <BrainCircuit className="h-4 w-4" /> : <Brain className="h-4 w-4" />}
      <span>{label}:</span>
      <span className="font-semibold">{enabled ? "ON" : "OFF"}</span>
    </button>
  );
}
