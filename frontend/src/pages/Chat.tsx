import { useEffect, useState } from "react";
import { Loader2, Send } from "lucide-react";
import { api } from "../api";
import { MemoryToggle } from "../components/MemoryToggle";
import { SourceTrace } from "../components/SourceTrace";
import { Timeline } from "../components/Timeline";
import type { Customer, Hit, PromiseRecord, Timeline as TimelineData } from "../types";

export function Chat() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [conversationId, setConversationId] = useState<string>("conv-live-1");
  const [useMemory, setUseMemory] = useState<boolean>(true);
  const [input, setInput] = useState<string>("");
  const [timeline, setTimeline] = useState<TimelineData | null>(null);
  const [lastHits, setLastHits] = useState<Hit[]>([]);
  const [lastPromises, setLastPromises] = useState<PromiseRecord[]>([]);
  const [compareOffReply, setCompareOffReply] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [sending, setSending] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .listCustomers()
      .then((list) => {
        if (!active) return;
        setCustomers(list);
        if (list.length > 0) {
          setSelectedId(list[0].id);
        }
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load customers");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    api
      .getCustomerTimeline(selectedId)
      .then((tl) => {
        if (active) setTimeline(tl);
      })
      .catch((err) => {
        if (active) setError(err.message || "Failed to load timeline");
      });
    return () => {
      active = false;
    };
  }, [selectedId]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !input.trim() || sending) return;
    setSending(true);
    setError(null);
    try {
      const res = await api.chat({
        customer_id: selectedId,
        conversation_id: conversationId.trim() || "conv-live-1",
        text: input.trim(),
        use_memory: useMemory,
      });
      setLastHits(res.hits);
      setLastPromises(res.promises);
      if (useMemory) {
        try {
          const offRes = await api.chat({
            customer_id: selectedId,
            conversation_id: `${conversationId.trim() || "conv-live-1"}-mem-off-cmp`,
            text: input.trim(),
            use_memory: false,
          });
          setCompareOffReply(offRes.reply.text);
        } catch {
          setCompareOffReply(null);
        }
      } else {
        setCompareOffReply(null);
      }
      setInput("");
      const tl = await api.getCustomerTimeline(selectedId);
      setTimeline(tl);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  }

  async function handleRetryCapture(messageId: number) {
    if (!selectedId) return;
    setError(null);
    try {
      const res = await api.retryCapture(messageId);
      setLastPromises(res.promises);
      const tl = await api.getCustomerTimeline(selectedId);
      setTimeline(tl);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Retry capture failed");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 py-12 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin text-aubergine" /> Loading customers...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-300 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-xs font-medium text-slate-600">
            Customer
            <select
              value={selectedId ?? ""}
              onChange={(e) => setSelectedId(Number(e.target.value))}
              className="ml-2 rounded-lg border border-slate-300 bg-mist/40 px-3 py-1.5 text-sm text-slate-900 focus:border-aubergine focus:outline-none"
            >
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.plan} · ${c.deal_value.toLocaleString()})
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600">
            Conversation ID
            <input
              type="text"
              value={conversationId}
              onChange={(e) => setConversationId(e.target.value)}
              className="ml-2 w-36 rounded-lg border border-slate-300 bg-mist/40 px-2.5 py-1.5 text-sm text-slate-900 focus:border-aubergine focus:outline-none"
            />
          </label>
        </div>
        <MemoryToggle enabled={useMemory} onChange={setUseMemory} />
      </div>

      {error && (
        <div className="rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {customers.length === 0 ? (
        <div className="rounded-xl border border-slate-300 bg-white p-8 text-center text-sm text-slate-600 shadow-sm">
          No customers yet. Run the seed script or create a customer via the API.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="flex flex-col rounded-xl border border-slate-300 bg-white shadow-sm lg:col-span-2">
            <div className="flex-1 space-y-3 overflow-y-auto p-4" style={{ maxHeight: "520px" }}>
              {!timeline || timeline.messages.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  No messages yet for this customer. Send a support question below.
                </p>
              ) : (
                timeline.messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex flex-col ${
                      m.role === "customer" ? "items-end" : "items-start"
                    }`}
                  >
                    <div
                      className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-sm ${
                        m.role === "customer"
                          ? "bg-aubergine text-white shadow-sm"
                          : "border border-slate-200 bg-mist/55 text-slate-900"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2 text-[10px] uppercase tracking-wider opacity-75">
                        <span>
                          {m.role} · {m.conversation_id}
                        </span>
                        {m.capture_pending && (
                          <button
                            type="button"
                            onClick={() => handleRetryCapture(m.id)}
                            className="rounded bg-marigold px-1.5 py-0.5 text-[10px] font-bold normal-case text-aubergine hover:bg-marigold/90"
                          >
                            Capture pending · Retry
                          </button>
                        )}
                      </div>
                      <p className="whitespace-pre-wrap">{m.text}</p>
                    </div>
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleSend} className="flex gap-2 border-t border-slate-200 p-3">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask a support question (e.g., Does Pro include SAML SSO?)"
                className="flex-1 rounded-lg border border-slate-300 bg-mist/35 px-3 py-2 text-sm text-slate-900 focus:border-aubergine focus:outline-none"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-aubergine px-4 py-2 text-sm font-semibold text-white hover:bg-aubergine/90 disabled:opacity-40"
              >
                {sending ? <Loader2 className="h-4 w-4 animate-spin text-marigold" /> : <Send className="h-4 w-4 text-marigold" />}
                Send
              </button>
            </form>
          </div>

          <div className="space-y-4">
            <SourceTrace
              hits={lastHits}
              title={useMemory ? "Recalled Facts (Memory ON)" : "Recalled Facts (Memory OFF)"}
              emptyText={
                useMemory
                  ? "No Hindsight facts recalled for the latest message."
                  : "Memory is OFF — agent saw only the current message."
              }
            />

            {compareOffReply && (
              <div className="rounded-xl border border-marigold/60 bg-marigold/15 p-3.5 text-xs shadow-sm">
                <h4 className="mb-1 font-semibold uppercase tracking-wider text-aubergine">
                  Memory OFF Comparison (0 recalled facts)
                </h4>
                <p className="whitespace-pre-wrap text-slate-800">{compareOffReply}</p>
              </div>
            )}

            {lastPromises.length > 0 && (
              <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 shadow-sm">
                <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-800">
                  Newly Captured Promises ({lastPromises.length})
                </h4>
                <ul className="space-y-1.5 text-xs text-slate-800">
                  {lastPromises.map((p) => (
                    <li key={p.id} className="rounded border border-emerald-200 bg-white p-2">
                      <div className="font-semibold text-emerald-800">
                        {p.policy_key} v{p.policy_version}
                      </div>
                      <div>{p.claim}</div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <Timeline timeline={timeline} />
          </div>
        </div>
      )}
    </div>
  );
}
