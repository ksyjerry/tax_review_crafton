"use client";

import { useEffect, useState, useCallback } from "react";
import { toast } from "sonner";
import {
  Save,
  BookOpen,
  Scale,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { getPrompts, updatePrompt, type PromptConfig } from "@/lib/api";

const CATEGORIES = [
  { key: "regulation", label: "세법 규정", icon: Scale, desc: "판정에 참고하는 세법 규정, Decision Tree, 세율표" },
  { key: "case", label: "판단 사례", icon: BookOpen, desc: "과거 유사 계약서의 세무 판단 사례" },
];

const SUB_LABELS: Record<string, string> = {
  classifier: "분류",
  vat: "부가가치세",
  wht: "원천징수",
};

export default function SettingsPage() {
  const [prompts, setPrompts] = useState<PromptConfig[]>([]);
  const [activeTab, setActiveTab] = useState("regulation");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editContent, setEditContent] = useState("");
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(() => {
    setLoading(true);
    getPrompts()
      .then((data) => setPrompts(data.prompts))
      .catch(() => toast.error("프롬프트 로딩 실패"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filtered = prompts.filter((p) => p.category === activeTab);

  const startEdit = (p: PromptConfig) => {
    setEditingId(p.id);
    setEditContent(p.content);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditContent("");
  };

  const saveEdit = async (id: string) => {
    try {
      await updatePrompt(id, { content: editContent });
      toast.success("저장되었습니다.");
      setEditingId(null);
      loadData();
    } catch {
      toast.error("저장 실패");
    }
  };

  const toggleActive = async (p: PromptConfig) => {
    try {
      await updatePrompt(p.id, { is_active: !p.is_active });
      toast.success(p.is_active ? "비활성화됨" : "활성화됨");
      loadData();
    } catch {
      toast.error("변경 실패");
    }
  };

  return (
    <div className="max-w-[900px] mx-auto space-y-5 px-6 py-6 overflow-y-auto h-full">
      {/* Tabs */}
      <div className="flex gap-px bg-border rounded overflow-hidden">
        {CATEGORIES.map((cat) => {
          const Icon = cat.icon;
          const isActive = activeTab === cat.key;
          const count = prompts.filter((p) => p.category === cat.key).length;
          return (
            <button
              key={cat.key}
              onClick={() => {
                setActiveTab(cat.key);
                cancelEdit();
                loadData();
              }}
              className={`flex-1 px-4 py-3 text-left cursor-pointer transition-colors ${
                isActive ? "bg-white" : "bg-[#fafafa] hover:bg-white"
              }`}
            >
              <div className="flex items-center gap-2 mb-0.5">
                <Icon className={`w-4 h-4 ${isActive ? "text-primary" : "text-muted-foreground"}`} />
                <span className={`text-[13px] font-medium ${isActive ? "text-foreground" : "text-muted-foreground"}`}>
                  {cat.label}
                </span>
                <span className="text-[11px] text-muted-foreground">
                  {count}
                </span>
              </div>
              <p className="text-[11px] text-muted-foreground">{cat.desc}</p>
            </button>
          );
        })}
      </div>

      {/* Content */}
      {loading ? (
        <div className="py-12 text-center text-[14px] text-muted-foreground">
          로딩 중...
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-white border border-border rounded px-5 py-12 text-center">
          <p className="text-[14px] text-muted-foreground">
            등록된 항목이 없습니다
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((p) => {
            const isEditing = editingId === p.id;

            return (
              <div
                key={p.id}
                className="bg-white border border-border rounded overflow-hidden"
              >
                {/* Header */}
                <div className="px-5 py-3 flex items-center justify-between border-b border-border bg-[#fafafa]">
                  <div className="flex items-center gap-3">
                    <span className="text-[12px] font-medium text-primary bg-primary/10 px-2 py-0.5 rounded-sm">
                      {SUB_LABELS[p.sub_category] || p.sub_category}
                    </span>
                    <span className="text-[13px] font-medium">
                      {p.title}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    {p.updated_at && (
                      <span className="text-[11px] text-muted-foreground">
                        {p.updated_at}
                      </span>
                    )}
                    <button
                      onClick={() => toggleActive(p)}
                      className={`relative w-10 h-[22px] rounded-full transition-colors cursor-pointer ${
                        p.is_active ? "bg-green-500" : "bg-gray-300"
                      }`}
                      title={p.is_active ? "활성" : "비활성"}
                    >
                      <span
                        className={`absolute top-[2px] left-[2px] w-[18px] h-[18px] bg-white rounded-full shadow transition-transform ${
                          p.is_active ? "translate-x-[18px]" : ""
                        }`}
                      />
                    </button>
                  </div>
                </div>

                {/* Content */}
                {isEditing ? (
                  <div className="p-4">
                    <textarea
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                      className="w-full h-[300px] text-[13px] font-mono bg-[#fafafa] border border-border rounded p-3 resize-y focus:outline-none focus:border-primary"
                    />
                    <div className="flex items-center gap-2 mt-3">
                      <Button
                        size="sm"
                        onClick={() => saveEdit(p.id)}
                        className="cursor-pointer"
                      >
                        <Save className="w-3.5 h-3.5 mr-1" />
                        저장
                      </Button>
                      <button
                        onClick={cancelEdit}
                        className="text-[12px] text-muted-foreground hover:text-foreground cursor-pointer px-3 py-1"
                      >
                        취소
                      </button>
                    </div>
                  </div>
                ) : (
                  <div
                    onClick={() => startEdit(p)}
                    className="px-5 py-4 cursor-pointer hover:bg-[#fafafa]/50 transition-colors"
                  >
                    <pre className="text-[12px] font-mono text-muted-foreground whitespace-pre-wrap leading-relaxed max-h-[200px] overflow-y-auto">
                      {p.content.length > 500
                        ? p.content.slice(0, 500) + "..."
                        : p.content}
                    </pre>
                    <p className="text-[11px] text-primary mt-2">
                      클릭하여 편집
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
