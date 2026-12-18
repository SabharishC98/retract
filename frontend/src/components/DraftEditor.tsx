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

  const wordCount = draftText.trim() ? draftText.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-4 rounded-sm border border-gold/45 bg-[#fcfaf6] p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-mono text-xs font-semibold uppercase tracking-widest text-navy">
          Remediation Draft
        </h4>
        <div className="flex items-center gap-2">
          <span className="font-mono text-[11px] text-slate-500">{wordCount} words</span>
          <button
            type="button"
            disabled={!draftText.trim()}
            onClick={() => {
              void navigator.clipboard
                .writeText(draftText)
                .then(() => {
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                })
                .catch(() => {});
            }}
            className="inline-flex items-center gap-1 rounded-sm border border-gold/50 bg-white px-2 py-0.5 font-mono text-[10px] uppercase text-navy hover:border-navy disabled:opacity-40"
          >
            {copied ? <Check className="h-3 w-3 text-emerald-700" /> : <Copy className="h-3 w-3 text-gold" />}
            {copied ? "Copied" : "Copy"}
          </button>
          <span className="rounded-sm bg-sand px-2 py-0.5 font-mono text-[11px] font-medium uppercase text-slate-700">
            {item.status}
          </span>
        </div>
      </div>

      <textarea
        rows={6}
        aria-label="Remediation draft message"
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
              disabled={saving || !reason.trim() || !actor.trim() || !item.draft.trim() || item.verdict === "unaffected"}
              title={
                item.verdict === "unaffected"
                  ? "Unaffected cases do not require remediation approval"
                  : !item.draft.trim()
                  ? "Write a non-empty draft before approving"
                  : undefined
              }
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
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            <span className="rounded border border-gold bg-gold/20 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-navy">
              Simulated Only
            </span>
            <span>Records status as sent and retains correction in Hindsight without transmitting real email.</span>
          </div>
          <button
            type="button"
            disabled={saving}
            onClick={onSend}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gold px-4 py-1.5 text-xs font-bold text-navy hover:bg-gold/90 disabled:opacity-40"
          >
            <Send className="h-3.5 w-3.5" />
            Record Simulated Send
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
