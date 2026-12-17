export interface Hit {
  text: string;
  document_id: string;
  tags: string[];
}

export interface HealthStatus {
  db: string;
  hindsight: string;
  llm: string;
}

export interface Customer {
  id: number;
  name: string;
  plan: string;
  deal_value: number;
  renewal_date: string | null;
}

export interface Message {
  id: number;
  customer_id: number;
  conversation_id: string;
  role: "customer" | "agent";
  text: string;
  created_at: string;
}

export interface PromiseRecord {
  id: number;
  customer_id: number;
  conversation_id: string;
  policy_key: string;
  policy_version: number;
  claim: string;
  quote: string;
  conditional: boolean;
  document_id: string;
  created_at: string;
}

export interface CaseRecord {
  id: number;
  change_id: number;
  promise_id: number;
  verdict: "affected" | "unaffected" | "unsure";
  reason: string;
  risk_score: number;
  draft: string;
  status: "open" | "approved" | "rejected" | "sent";
  decided_by: string | null;
  decision_reason: string | null;
  updated_at: string;
}

export interface CaseListItem extends CaseRecord {
  customer_id: number;
  customer_name: string;
  customer_plan: string;
  deal_value: number;
  renewal_date: string | null;
  policy_key: string;
  policy_version: number;
  claim: string;
  quote: string;
  conditional: boolean;
  document_id: string;
  conversation_id: string;
}

export interface Suggestion {
  action: "grandfather" | "notify" | "offer";
  rationale: string;
  sources: Hit[];
}

export interface CaseDetail {
  case: CaseListItem;
  suggestion: Suggestion | null;
}

export interface Timeline {
  customer: Customer;
  messages: Message[];
  promises: PromiseRecord[];
  cases: CaseRecord[];
}

export interface ChatResponse {
  reply: Message;
  hits: Hit[];
  promises: PromiseRecord[];
}

export interface Policy {
  id: number;
  key: string;
  version: number;
  text: string;
  effective_at: string;
  active: boolean;
}

export interface ChangeCounts {
  total: number;
  affected: number;
  unaffected: number;
  unsure: number;
  open: number;
  approved: number;
  rejected: number;
  sent: number;
}

export interface ChangeRecord {
  id: number;
  policy_key: string;
  old_version: number;
  new_version: number;
  status: string;
  error: string | null;
  created_at: string;
  counts: ChangeCounts;
  old_text: string | null;
  new_text: string | null;
}

export interface AnalyzeResponse {
  change_id: number;
  status: string;
  candidates?: number | null;
  message?: string | null;
}

export interface EvalMethodMetrics {
  method: string;
  precision: number;
  recall: number;
  f1: number;
  avg_latency_ms: number;
  total_cases: number;
  tp: number;
  fp: number;
  fn: number;
}

export interface EvalResults {
  generated_at: string;
  dataset_size: number;
  methods: EvalMethodMetrics[];
}
