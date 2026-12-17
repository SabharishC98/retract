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
          ? "border-aubergine bg-aubergine text-white shadow-sm hover:bg-aubergine/90"
          : "border-slate-300 bg-mist text-slate-700 hover:bg-slate-300/60"
      }`}
    >
      {enabled ? <BrainCircuit className="h-4 w-4 text-marigold" /> : <Brain className="h-4 w-4" />}
      <span>{label}:</span>
      <span className="font-semibold">{enabled ? "ON" : "OFF"}</span>
    </button>
  );
}
