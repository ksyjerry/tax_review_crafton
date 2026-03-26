"use client";

import { useEffect, useState, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { PdfViewer, type PdfViewerHandle } from "@/components/pdf-viewer";
import { FileSearch, Pencil } from "lucide-react";
import { toast } from "sonner";
import { getReviewReport, correctChecklistItem } from "@/lib/api";
import { ANSWER_OPTIONS } from "@/lib/answer-options";
import type {
  ReviewReport,
  ChecklistItem,
  ReviewResult,
  RiskLevel,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const resultConfig: Record<
  ReviewResult,
  { icon: typeof CheckCircle2; color: string; bg: string; label: string }
> = {
  PASS: { icon: CheckCircle2, color: "text-green-700", bg: "bg-green-50", label: "확인완료" },
  FAIL: { icon: AlertTriangle, color: "text-amber-600", bg: "bg-amber-50", label: "확인필요" },
  REVIEW_NEEDED: { icon: AlertTriangle, color: "text-amber-600", bg: "bg-amber-50", label: "확인필요" },
};

const riskStyle: Record<RiskLevel, string> = {
  LOW: "text-green-700",
  MEDIUM: "text-amber-600",
  HIGH: "text-[#E8400C]",
};

export default function ReviewDetailPage() {
  const params = useParams();
  const router = useRouter();
  const contractId = params.contractId as string;
  const [report, setReport] = useState<ReviewReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedItem, setExpandedItem] = useState<string | null>(null);
  const [correctingItem, setCorrectingItem] = useState<ChecklistItem | null>(null);
  const pdfRef = useRef<PdfViewerHandle>(null);

  const loadReport = () => {
    getReviewReport(contractId)
      .then(setReport)
      .catch(() => router.push("/review"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadReport();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contractId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="animate-spin w-6 h-6 border-2 border-primary border-t-transparent rounded-full" />
      </div>
    );
  }

  if (!report) return null;

  const { classification: cls, summary, checklist } = report;
  const vatItems = checklist.filter((i) => i.id.startsWith("VAT"));
  const whtItems = checklist.filter((i) => i.id.startsWith("WHT"));
  const pdfUrl = `${API_BASE}/api/reviews/${contractId}/pdf`;

  return (
    <div className="flex flex-col h-[calc(100dvh-3.5rem)]">
      {/* Header */}
      <div className="flex items-center gap-3 px-6 py-3 border-b border-border bg-white shrink-0">
        <Link
          href="/review"
          className="text-[12px] text-muted-foreground hover:text-foreground flex items-center gap-1"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          목록
        </Link>
        <span className="text-border">|</span>
        <h1 className="text-[15px] font-semibold">{report.contract_title}</h1>
        <span className="text-[12px] text-muted-foreground">
          {report.review_date}
        </span>
        <div className="ml-auto flex items-center gap-4 text-[13px]">
          <span>{cls.transaction_type}</span>
          <span className="text-muted-foreground">·</span>
          <span>{cls.counterparty_type}</span>
          <span className="text-muted-foreground text-[12px]">
            확인완료 {summary.pass_count} · 확인필요 {summary.review_needed_count}
          </span>
        </div>
      </div>

      {/* Split Layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Left — Checklist */}
        <div className="w-[520px] shrink-0 border-r border-border overflow-y-auto bg-white">
          <ChecklistSection
            title="부가가치세"
            items={vatItems}
            expandedItem={expandedItem}
            onToggle={setExpandedItem}
            onGoToPage={(p) => pdfRef.current?.goToPage(p)}
            onCorrect={setCorrectingItem}
          />
          <ChecklistSection
            title="원천징수"
            items={whtItems}
            expandedItem={expandedItem}
            onToggle={setExpandedItem}
            onGoToPage={(p) => pdfRef.current?.goToPage(p)}
            onCorrect={setCorrectingItem}
          />
        </div>

        {/* Right — PDF Viewer */}
        <div className="flex-1 overflow-hidden">
          <PdfViewer ref={pdfRef} url={pdfUrl} />
        </div>
      </div>

      {/* 수정 다이얼로그 */}
      {correctingItem && (
        <CorrectionDialog
          contractId={contractId}
          item={correctingItem}
          onClose={() => setCorrectingItem(null)}
          onSaved={() => {
            setCorrectingItem(null);
            loadReport();
          }}
        />
      )}
    </div>
  );
}

function CorrectionDialog({
  contractId,
  item,
  onClose,
  onSaved,
}: {
  contractId: string;
  item: ChecklistItem;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [answer, setAnswer] = useState(item.answer || "");
  const [finding, setFinding] = useState("");
  const [addToLearning, setAddToLearning] = useState(true);
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    if (!answer.trim()) {
      toast.error("판단 결과를 입력해주세요.");
      return;
    }
    if (!finding.trim()) {
      toast.error("수정 사유를 입력해주세요.");
      return;
    }

    setSaving(true);
    try {
      await correctChecklistItem(contractId, item.id, {
        answer: answer.trim(),
        finding: finding.trim(),
        add_to_learning: addToLearning,
      });
      toast.success(
        addToLearning
          ? "수정 완료 — 판단 사례에 반영되었습니다."
          : "수정 완료"
      );
      onSaved();
    } catch {
      toast.error("수정 실패");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg w-[480px] max-h-[90vh] overflow-y-auto shadow-xl">
        {/* Header */}
        <div className="px-6 py-4 border-b border-border">
          <h3 className="text-[15px] font-semibold">판단 수정</h3>
          <p className="text-[12px] text-muted-foreground mt-0.5">
            {item.id} — {item.item}
          </p>
        </div>

        {/* Body */}
        <div className="px-6 py-5 space-y-4">
          {/* AI 원래 판단 */}
          <div className="bg-[#fafafa] rounded px-4 py-3">
            <p className="text-[11px] text-muted-foreground mb-1">AI 판단</p>
            <p className="text-[14px] font-semibold">{item.answer || "-"}</p>
            {item.finding && (
              <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed">
                {item.finding}
              </p>
            )}
          </div>

          {/* 수정 판단 결과 */}
          <div>
            <label className="text-[13px] font-medium block mb-1.5">
              수정 판단 결과
            </label>
            <select
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              className="w-full h-9 px-3 text-[13px] border border-border rounded focus:outline-none focus:border-primary bg-white cursor-pointer"
            >
              <option value="">선택하세요</option>
              {(ANSWER_OPTIONS[item.id] || []).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>

          {/* 수정 사유 */}
          <div>
            <label className="text-[13px] font-medium block mb-1.5">
              수정 사유
            </label>
            <textarea
              value={finding}
              onChange={(e) => setFinding(e.target.value)}
              placeholder="수정 이유와 근거를 작성해주세요"
              rows={4}
              className="w-full px-3 py-2 text-[13px] border border-border rounded resize-y focus:outline-none focus:border-primary"
            />
          </div>

          {/* 학습 반영 토글 */}
          <div className="flex items-center justify-between py-2 px-1">
            <div>
              <p className="text-[13px] font-medium">학습에 반영</p>
              <p className="text-[11px] text-muted-foreground">
                판단 사례에 추가하여 다음 검토 시 활용
              </p>
            </div>
            <div className="flex items-center gap-2">
              <span className={`text-[12px] font-medium ${addToLearning ? "text-green-600" : "text-muted-foreground"}`}>
                {addToLearning ? "ON" : "OFF"}
              </span>
              <button
                onClick={() => setAddToLearning(!addToLearning)}
                className={`relative w-11 h-6 rounded-full transition-colors cursor-pointer ${
                  addToLearning ? "bg-green-500" : "bg-gray-300"
                }`}
              >
                <span
                  className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${
                    addToLearning ? "translate-x-5" : ""
                  }`}
                />
              </button>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-border">
          {saving ? (
            <div className="flex items-center justify-center gap-3 py-2">
              <div className="w-5 h-5 border-2 border-primary border-t-transparent rounded-full animate-spin" />
              <span className="text-[13px] text-muted-foreground">
                {addToLearning
                  ? "LLM이 사용자 Feedback을 반영하고 있습니다..."
                  : "저장 중..."}
              </span>
            </div>
          ) : (
            <div className="flex items-center justify-end gap-2">
              <button
                onClick={onClose}
                className="px-4 py-2 text-[13px] text-muted-foreground hover:text-foreground cursor-pointer"
              >
                취소
              </button>
              <button
                onClick={handleSave}
                className="px-4 py-2 bg-primary text-white text-[13px] font-medium rounded hover:bg-primary/90 transition-colors cursor-pointer"
              >
                등록
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function ChecklistSection({
  title,
  items,
  expandedItem,
  onToggle,
  onGoToPage,
  onCorrect,
}: {
  title: string;
  items: ChecklistItem[];
  expandedItem: string | null;
  onToggle: (id: string | null) => void;
  onGoToPage: (page: number) => void;
  onCorrect: (item: ChecklistItem) => void;
}) {
  return (
    <div>
      <div className="px-4 py-2.5 border-b border-border bg-[#fafafa] flex items-center justify-between sticky top-0 z-10">
        <h2 className="text-[13px] font-semibold">{title}</h2>
        <span className="text-[11px] text-muted-foreground">{items.length}항목</span>
      </div>

      <div className="divide-y divide-border">
        {items.map((item) => {
          const cfg = resultConfig[item.result];
          const Icon = cfg.icon;
          const isOpen = expandedItem === item.id;

          return (
            <div key={item.id}>
              <button
                onClick={() => onToggle(isOpen ? null : item.id)}
                className="w-full px-4 py-2.5 flex items-center gap-2.5 hover:bg-[#fafafa] transition-colors text-left cursor-pointer"
              >
                <Icon className={`w-4 h-4 shrink-0 ${cfg.color}`} />
                <span className="text-[11px] font-mono text-muted-foreground w-14 shrink-0">
                  {item.id}
                </span>
                <span className="w-[200px] shrink-0 text-[13px]">{item.item}</span>
                <span className="flex-1 text-[13px] font-semibold text-foreground text-center">
                  {item.answer || "-"}
                </span>
                <span
                  className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-sm ${cfg.bg} ${cfg.color}`}
                >
                  {cfg.label}
                </span>
                {isOpen ? (
                  <ChevronUp className="w-3 h-3 text-muted-foreground" />
                ) : (
                  <ChevronDown className="w-3 h-3 text-muted-foreground" />
                )}
              </button>

              {isOpen && (
                <div className="px-4 pb-3 bg-[#fafafa] border-t border-border">
                  <div className="pl-[calc(1rem+3.5rem)] space-y-2 pt-2.5">
                    {item.finding && (
                      <p className="text-[12px] leading-relaxed">{item.finding}</p>
                    )}
                    {item.evidence.legal_basis && (
                      <div className="text-[12px] text-muted-foreground">
                        <span className="font-medium text-foreground">법적 근거:</span>{" "}
                        {item.evidence.legal_basis}
                      </div>
                    )}
                    {item.evidence.clause_ref && (
                      <div className="text-[12px] text-muted-foreground flex items-center gap-2">
                        <div>
                          <span className="font-medium text-foreground">관련 조항:</span>{" "}
                          {item.evidence.clause_ref}
                          {item.evidence.page_numbers.length > 0 && (
                            <span className="ml-1">
                              (p.{item.evidence.page_numbers.join(", ")})
                            </span>
                          )}
                        </div>
                        {item.evidence.page_numbers.length > 0 && (
                          <button
                            onClick={() => onGoToPage(item.evidence.page_numbers[0])}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-primary/10 text-primary text-[11px] font-medium hover:bg-primary/20 transition-colors shrink-0 cursor-pointer"
                          >
                            <FileSearch className="w-3 h-3" />
                            원문 바로가기
                          </button>
                        )}
                      </div>
                    )}
                    {item.evidence.clause_text && (
                      <div className="bg-white border border-border rounded px-2.5 py-1.5 text-[11px] text-muted-foreground italic">
                        &ldquo;{item.evidence.clause_text}&rdquo;
                      </div>
                    )}

                    {/* 사용자 수정 버튼 */}
                    <div className="pt-1">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onCorrect(item);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-primary/10 border border-primary/20 text-[11px] font-medium text-primary hover:bg-primary/20 transition-colors cursor-pointer"
                      >
                        <Pencil className="w-3 h-3" />
                        판단 수정
                      </button>
                      {item.user_confirmed && item.user_note && (
                        <span className="ml-3 text-[11px] text-primary">
                          수정됨: {item.user_note.slice(0, 40)}
                          {(item.user_note?.length ?? 0) > 40 ? "..." : ""}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
