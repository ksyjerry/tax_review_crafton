"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { getReviewList } from "@/lib/api";
import type { ReviewListItem, RiskLevel } from "@/lib/types";

const riskStyle: Record<RiskLevel, string> = {
  LOW: "text-green-700",
  MEDIUM: "text-amber-600",
  HIGH: "text-[#E8400C]",
};

export default function DashboardPage() {
  const [reviews, setReviews] = useState<ReviewListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReviewList()
      .then((data) => setReviews(data.reviews))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5 max-w-[1400px] mx-auto px-6 py-6 overflow-y-auto h-full">
      {/* Contracts Table */}
      <div className="bg-white rounded border border-border">
        <div className="px-5 py-4 border-b border-border flex items-center justify-between">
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
              첫 계약서 업로드하기 →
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
                  Pass
                </th>
                <th className="text-center px-4 py-3 font-medium text-muted-foreground">
                  Fail
                </th>
                <th className="text-center px-4 py-3 font-medium text-muted-foreground">
                  Review
                </th>
                <th className="text-left px-4 py-3 font-medium text-muted-foreground">
                  위험도
                </th>
                <th className="text-left px-4 py-3 font-medium text-muted-foreground">
                  검토일
                </th>
                <th className="px-4 py-3 w-10"></th>
              </tr>
            </thead>
            <tbody>
              {reviews.map((r) => (
                <tr
                  key={r.contract_id}
                  className="border-b border-border last:border-0 hover:bg-[#fafafa] transition-colors"
                >
                  <td className="px-5 py-3.5 font-medium text-foreground">
                    {r.contract_title}
                  </td>
                  <td className="px-4 py-3.5 text-muted-foreground">
                    {r.classification.transaction_type || "-"}
                  </td>
                  <td className="px-4 py-3.5 text-center font-medium">
                    {r.summary.pass_count}
                  </td>
                  <td className="px-4 py-3.5 text-center font-medium text-[#E8400C]">
                    {r.summary.fail_count}
                  </td>
                  <td className="px-4 py-3.5 text-center font-medium text-amber-600">
                    {r.summary.review_needed_count}
                  </td>
                  <td className="px-4 py-3.5">
                    <span
                      className={`font-semibold ${riskStyle[r.summary.overall_risk]}`}
                    >
                      {r.summary.overall_risk}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 text-muted-foreground text-[13px]">
                    {r.review_date}
                  </td>
                  <td className="px-4 py-3.5">
                    <Link
                      href={`/review/${r.contract_id}`}
                      className="text-muted-foreground hover:text-foreground"
                    >
                      <ArrowRight className="w-4 h-4" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
