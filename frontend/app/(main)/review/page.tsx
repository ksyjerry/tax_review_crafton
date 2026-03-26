"use client";

import { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { getReviewList, deleteContract } from "@/lib/api";
import type { ReviewListItem } from "@/lib/types";

export default function ReviewListPage() {
  const [reviews, setReviews] = useState<ReviewListItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(() => {
    getReviewList()
      .then((data) => setReviews(data.reviews))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadData();
    // 진행 중인 건이 있으면 5초마다 폴링
    const interval = setInterval(loadData, 5000);
    return () => clearInterval(interval);
  }, [loadData]);

  const handleDelete = async (id: string, title: string) => {
    if (!confirm(`"${title}" 검토 결과를 삭제하시겠습니까?`)) return;
    try {
      await deleteContract(id);
      toast.success("삭제되었습니다.");
      loadData();
    } catch {
      toast.error("삭제에 실패했습니다.");
    }
  };

  return (
    <div className="space-y-5 max-w-[1400px] mx-auto px-6 py-6 overflow-y-auto h-full">
      <div className="flex items-center justify-between">
        <h2 className="text-[16px] font-semibold text-foreground">
          계약서 Tax 검토 목록
        </h2>
        <Link
          href="/upload"
          className="text-[13px] font-medium text-primary hover:underline"
        >
          + 새 계약서 업로드
        </Link>
      </div>

      <div className="bg-white border border-border rounded overflow-hidden">
        {loading ? (
          <div className="px-5 py-16 text-center text-[14px] text-muted-foreground">
            로딩 중...
          </div>
        ) : reviews.length === 0 ? (
          <div className="px-5 py-16 text-center">
            <p className="text-[14px] text-muted-foreground mb-3">
              아직 검토된 계약서가 없습니다
            </p>
            <Link
              href="/upload"
              className="text-[14px] font-medium text-primary hover:underline"
            >
              계약서 업로드하기 →
            </Link>
          </div>
        ) : (
          <table className="w-full text-[14px]">
            <thead>
              <tr className="border-b border-border bg-[#fafafa]">
                <th className="text-left px-5 py-3 font-medium text-muted-foreground">
                  계약서명
                </th>
                <th className="text-left px-4 py-3 font-medium text-muted-foreground">
                  거래유형
                </th>
                <th className="text-center px-4 py-3 font-medium text-muted-foreground">
                  확인완료
                </th>
                <th className="text-center px-4 py-3 font-medium text-muted-foreground">
                  확인필요
                </th>
                <th className="text-left px-4 py-3 font-medium text-muted-foreground">
                  검토일
                </th>
                <th className="text-center px-4 py-3 font-medium text-muted-foreground">
                  상태
                </th>
                <th className="px-4 py-3 w-10"></th>
              </tr>
            </thead>
            <tbody>
              {reviews.map((r) => {
                const isCompleted = r.status === "completed";
                const isProcessing = r.status === "processing";

                return (
                  <tr
                    key={r.contract_id}
                    className="border-b border-border last:border-0 hover:bg-[#fafafa] transition-colors cursor-pointer"
                  >
                    {/* 계약서명 — 클릭 시 상세 이동 */}
                    <td className="px-5 py-3.5">
                      {isCompleted ? (
                        <Link
                          href={`/review/${r.contract_id}`}
                          className="font-medium text-foreground hover:text-primary hover:underline transition-colors"
                        >
                          {r.contract_title}
                        </Link>
                      ) : (
                        <span className="font-medium text-muted-foreground">
                          {r.contract_title}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-muted-foreground">
                      {isCompleted
                        ? r.classification.transaction_type || "-"
                        : "-"}
                    </td>
                    <td className="px-4 py-3.5 text-center font-medium">
                      {isCompleted ? r.summary.pass_count : "-"}
                    </td>
                    <td className="px-4 py-3.5 text-center font-medium text-amber-600">
                      {isCompleted ? r.summary.review_needed_count : "-"}
                    </td>
                    <td className="px-4 py-3.5 text-muted-foreground text-[13px]">
                      {r.review_date || r.created_at}
                    </td>

                    {/* 상태 신호등 */}
                    <td className="px-4 py-3.5 text-center">
                      {isCompleted ? (
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="relative flex h-2.5 w-2.5">
                            <span className="h-2.5 w-2.5 rounded-full bg-green-500" />
                          </span>
                          <span className="text-[12px] text-green-700 font-medium">
                            분석완료
                          </span>
                        </div>
                      ) : isProcessing ? (
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="relative flex h-2.5 w-2.5">
                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#E8400C] opacity-75" />
                            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#E8400C]" />
                          </span>
                          <span className="text-[12px] text-[#E8400C] font-medium">
                            분석 중
                          </span>
                        </div>
                      ) : (
                        <div className="flex items-center justify-center gap-1.5">
                          <span className="h-2.5 w-2.5 rounded-full bg-gray-400" />
                          <span className="text-[12px] text-gray-500 font-medium">
                            실패
                          </span>
                        </div>
                      )}
                    </td>

                    {/* 삭제 버튼 */}
                    <td className="px-4 py-3.5">
                      <button
                        onClick={() =>
                          handleDelete(r.contract_id, r.contract_title)
                        }
                        className="text-muted-foreground/40 hover:text-[#E8400C] transition-colors cursor-pointer"
                        title="삭제"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
