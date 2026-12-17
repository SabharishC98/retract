import { useEffect, useState } from "react";
import { Check, CheckCircle2, Copy, Save, Send, XCircle } from "lucide-react";
import type { CaseListItem } from "../types";

interface DraftEditorProps {
  item: CaseListItem;
  saving: boolean;
  onSaveDraft: (text: string) => Promise<void>;
  onDecide: (action: "approve" | "reject", reason: string, actor: string) => Promise<void>;
  onSend: () => Promise<void>;
}

export function DraftEditor({
  item,
  saving,
  onSaveDraft,
  onDecide,
  onSend,
}: DraftEditorProps) {
  const [draftText, setDraftText] = useState(item.draft);
  const [reason, setReason] = useState(item.decision_reason || "");
  const [actor, setActor] = useState(item.decided_by || "Support Lead");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setDraftText(item.draft);
    setReason(item.decision_reason || "");
    setActor(item.decided_by || "Support Lead");
  }, [item.id, item.draft, item.decision_reason, item.decided_by]);

  const canEdit = item.status === "open" || item.status === "approved";
  const canDecide = item.status === "open";
  const canSend = item.status === "approved";

  return (
    <div className="space-y-4 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold text-navy">Remediation Draft</h4>
        <span className="rounded bg-sand px-2 py-0.5 text-xs font-medium text-slate-700">
          Status: {item.status}
        </span>
      </div>

      <textarea
        rows={6}
        value={draftText}
        disabled={!canEdit || saving}
        onChange={(e) => setDraftText(e.target.value)}
        placeholder="No draft generated (only affected cases receive automatic drafts, or write one here)."
        className="w-full rounded-lg border border-slate-300 bg-sand/35 p-3 text-sm text-slate-900 focus:border-navy focus:outline-none disabled:opacity-60"
      />

      {canEdit && (
        <div className="flex justify-end">
          <button
            type="button"
            disabled={saving || !draftText.trim() || draftText === item.draft}
            onClick={() => onSaveDraft(draftText)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-sand px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-300/70 disabled:opacity-40"
          >
            <Save className="h-3.5 w-3.5" />
            Save Draft
          </button>
        </div>
      )}

      {canDecide && (
        <div className="space-y-2.5 border-t border-slate-200 pt-3">
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input
              type="text"
              value={actor}
              onChange={(e) => setActor(e.target.value)}
              placeholder="Reviewer name"
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 focus:border-navy focus:outline-none"
            />
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Decision reason (retained in Hindsight)"
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 focus:border-navy focus:outline-none"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={saving || !reason.trim() || !actor.trim()}
              onClick={() => onDecide("approve", reason.trim(), actor.trim())}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-navy/90 disabled:opacity-40"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-gold" />
              Approve
            </button>
            <button
              type="button"
              disabled={saving || !reason.trim() || !actor.trim()}
              onClick={() => onDecide("reject", reason.trim(), actor.trim())}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-rose-50 px-3.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-40"
            >
              <XCircle className="h-3.5 w-3.5" />
              Reject
            </button>
          </div>
        </div>
      )}

      {canSend && (
        <div className="flex items-center justify-between border-t border-slate-200 pt-3">
          <span className="text-xs text-slate-600">
            Simulated send only (records status as sent without external delivery).
          </span>
          <button
            type="button"
            disabled={saving}
            onClick={onSend}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gold px-4 py-1.5 text-xs font-bold text-navy hover:bg-gold/90 disabled:opacity-40"
          >
            <Send className="h-3.5 w-3.5" />
            Simulated Send
          </button>
        </div>
      )}

      {item.status === "sent" && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-800">
          Sent (simulated) — approved by {item.decided_by}: {item.decision_reason}
        </div>
      )}
      {item.status === "rejected" && (
        <div className="rounded-lg border border-slate-200 bg-sand p-2.5 text-xs text-slate-600">
          Rejected by {item.decided_by}: {item.decision_reason}
        </div>
      )}
    </div>
  );
}
