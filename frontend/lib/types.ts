export type ReviewResult = "PASS" | "FAIL" | "REVIEW_NEEDED";

// UI 표시용 라벨
export const RESULT_LABEL: Record<ReviewResult, string> = {
  PASS: "확인완료",
  FAIL: "조치필요",
  REVIEW_NEEDED: "확인필요",
};
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";

export interface Evidence {
  clause_ref: string;
  clause_text: string;
  page_numbers: number[];
  legal_basis: string;
}

export interface ChecklistItem {
  id: string;
  category: string;
  item: string;
  answer: string;
  result: ReviewResult;
  finding: string;
  evidence: Evidence;
  confidence: number;
  vision_verified: boolean;
  user_confirmed: boolean;
  user_corrected_result?: ReviewResult;
  user_note?: string;
}

export interface ClassificationResult {
  transaction_type: string;
  domestic_or_foreign: string;
  counterparty_type: string;
  counterparty_country: string;
  income_type: string;
  classification_reasoning: string;
}

export interface ReviewSummary {
  total_items: number;
  pass_count: number;
  fail_count: number;
  review_needed_count: number;
  overall_risk: RiskLevel;
}

export interface ReviewReport {
  contract_id: string;
  contract_title: string;
  review_date: string;
  classification: ClassificationResult;
  summary: ReviewSummary;
  checklist: ChecklistItem[];
}

export interface JobStatus {
  job_id: string;
  status: "processing" | "completed" | "failed";
  progress: number;
  step: string;
  error: string | null;
  contract_filename: string;
  page_count: number;
  logs: { time: string; msg: string }[];
}

export interface ReviewListItem {
  contract_id: string;
  contract_title: string;
  status: "processing" | "completed" | "failed";
  error?: string | null;
  review_date: string;
  created_at: string;
  classification: ClassificationResult;
  summary: ReviewSummary;
}
