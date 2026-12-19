export type RiskLevel = "high" | "medium" | "low";

export interface Reason {
  feature: string;
  effect: number;
  direction: "raises risk" | "lowers risk";
}

export interface QueueItem {
  id: number;
  title: string;
  excerpt: string;
  tags: string[];
  posted_at: string;
  risk: number;
  risk_level: RiskLevel;
  reasons: Reason[];
  actual_unanswered: number | null;
}

export interface Prediction {
  risk: number;
  risk_level: RiskLevel;
  flagged: boolean;
  threshold: number;
  reasons: Reason[];
  model_version: string;
}

export interface Simulation {
  threshold: number;
  precision: number;
  recall: number;
  f1: number;
  flagged_per_day: number;
  total_cost: number;
  cost_fn: number;
  cost_fp: number;
  confusion: { tn: number; fp: number; fn: number; tp: number };
}

export interface ComparisonRow {
  model: string;
  val_pr_auc: number;
  val_roc_auc: number;
  test_pr_auc: number;
  test_roc_auc: number;
}

export interface Report {
  model: string;
  threshold: number;
  high_cutoff: number;
  cost_fn: number;
  cost_fp: number;
  review_frac: number;
  test: {
    pr_auc: number;
    roc_auc: number;
    precision: number;
    recall: number;
    f1: number;
    confusion: { tn: number; fp: number; fn: number; tp: number };
    precision_at_k: number;
    recall_at_k: number;
    reviewed_per_day: number;
    total_cost: number;
    flagged_per_day: number;
  };
  comparison: ComparisonRow[];
  pr_curve: { recall: number; precision: number }[];
  calibration: { predicted: number; actual: number }[];
  calibration_max_gap: number;
  permutation_importance: { feature: string; drop: number; std: number }[];
  costs?: Record<"validation" | "test", {
    model: number;
    flag_all: number;
    flag_none: number;
    share_flagged: number;
    mean_predicted: number;
    actual_rate: number;
  }>;
  test_by_year?: {
    year: number;
    questions: number;
    actual_rate: number;
    mean_predicted: number;
    pr_auc_lift: number;
  }[];
  test_rows: number;
  test_days: number;
  test_positive_rate: number;
  test_start: string;
  test_end: string;
}

export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep status text */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  queue: (params: Record<string, string>) => {
    const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== ""));
    return request<QueueItem[]>(`/queue?${q}`);
  },
  predict: (body: { title: string; body: string; tags: string[] }) =>
    request<Prediction>("/predict", { method: "POST", body: JSON.stringify(body) }),
  report: () => request<Report>("/model/report"),
  simulate: (body: { threshold?: number; cost_fn?: number; cost_fp?: number }) =>
    request<Simulation>("/simulate-threshold", { method: "POST", body: JSON.stringify(body) }),
};
