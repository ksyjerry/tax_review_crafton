import type { JobStatus, ReviewReport, ReviewListItem } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function uploadContract(
  file: File
): Promise<{ job_id: string; status: string; message: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/api/upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Upload failed" }));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function getJobStatus(jobId: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE}/api/status/${jobId}`);
  if (!res.ok) throw new Error("Failed to get status");
  return res.json();
}

export async function getReviewReport(
  contractId: string
): Promise<ReviewReport> {
  const res = await fetch(`${API_BASE}/api/reviews/${contractId}`);
  if (!res.ok) throw new Error("Failed to get review");
  return res.json();
}

export async function getReviewList(): Promise<{ reviews: ReviewListItem[] }> {
  const res = await fetch(`${API_BASE}/api/reviews`);
  if (!res.ok) throw new Error("Failed to get reviews");
  return res.json();
}

// ── Prompts ──

export interface PromptConfig {
  id: string;
  category: string;
  sub_category: string;
  title: string;
  content: string;
  is_active: boolean;
  sort_order: number;
  updated_at: string;
}

export async function getPrompts(
  category?: string
): Promise<{ prompts: PromptConfig[] }> {
  const params = category ? `?category=${category}` : "";
  const res = await fetch(`${API_BASE}/api/prompts${params}`);
  if (!res.ok) throw new Error("Failed to get prompts");
  return res.json();
}

export async function updatePrompt(
  id: string,
  updates: { title?: string; content?: string; is_active?: boolean }
): Promise<void> {
  const res = await fetch(`${API_BASE}/api/prompts/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(updates),
  });
  if (!res.ok) throw new Error("Failed to update prompt");
}

export async function correctChecklistItem(
  contractId: string,
  itemId: string,
  data: { answer: string; finding: string; add_to_learning: boolean }
): Promise<{ message: string; added_to_learning: boolean }> {
  const res = await fetch(
    `${API_BASE}/api/reviews/${contractId}/checklist/${itemId}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }
  );
  if (!res.ok) throw new Error("Failed to correct item");
  return res.json();
}

export async function deleteContract(contractId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/reviews/${contractId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete");
}
