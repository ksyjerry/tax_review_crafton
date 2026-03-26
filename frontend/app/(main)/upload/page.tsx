"use client";

import { useCallback, useEffect, useState, useRef } from "react";
import { useRouter } from "next/navigation";
import { useDropzone } from "react-dropzone";
import { toast } from "sonner";
import {
  Upload,
  FileText,
  X,
  Loader2,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { uploadContract, getJobStatus } from "@/lib/api";
import type { JobStatus } from "@/lib/types";

const MAX_FILES = 20;

interface FileJob {
  file: File;
  jobId: string | null;
  status: "pending" | "uploading" | "processing" | "completed" | "failed";
  progress: number;
  step: string;
  error: string | null;
}

export default function UploadPage() {
  const router = useRouter();
  const [files, setFiles] = useState<File[]>([]);
  const [jobs, setJobs] = useState<FileJob[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const pollRefs = useRef<Map<string, ReturnType<typeof setInterval>>>(
    new Map()
  );

  // 페이지 떠날 때 모든 폴링 정리
  useEffect(() => {
    return () => {
      pollRefs.current.forEach((interval) => clearInterval(interval));
    };
  }, []);

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      const pdfs = acceptedFiles.filter(
        (f) => f.type === "application/pdf"
      );
      if (pdfs.length === 0) {
        toast.error("PDF 파일만 업로드 가능합니다.");
        return;
      }
      setFiles((prev) => {
        const combined = [...prev, ...pdfs];
        if (combined.length > MAX_FILES) {
          toast.error(`최대 ${MAX_FILES}개까지 업로드 가능합니다.`);
          return combined.slice(0, MAX_FILES);
        }
        return combined;
      });
    },
    []
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    maxFiles: MAX_FILES,
    disabled: isRunning,
    multiple: true,
  });

  const removeFile = (index: number) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async () => {
    if (files.length === 0) return;
    setIsRunning(true);

    // FileJob 초기화
    const initialJobs: FileJob[] = files.map((f) => ({
      file: f,
      jobId: null,
      status: "pending",
      progress: 0,
      step: "대기 중...",
      error: null,
    }));
    setJobs(initialJobs);

    // 모든 파일을 동시 업로드 + 폴링
    for (let i = 0; i < files.length; i++) {
      uploadAndPoll(i, files[i]);
    }
  };

  const uploadAndPoll = async (index: number, file: File) => {
    // 업로드
    updateJob(index, { status: "uploading", step: "업로드 중..." });
    try {
      const { job_id } = await uploadContract(file);
      updateJob(index, {
        jobId: job_id,
        status: "processing",
        step: "분석 시작...",
        progress: 5,
      });

      // 폴링 시작
      const interval = setInterval(async () => {
        try {
          const s = await getJobStatus(job_id);
          updateJob(index, {
            status: s.status === "completed" ? "completed" : s.status === "failed" ? "failed" : "processing",
            progress: s.progress,
            step: s.step,
            error: s.error,
          });

          if (s.status === "completed" || s.status === "failed") {
            clearInterval(interval);
            pollRefs.current.delete(job_id);
            checkAllDone();
          }
        } catch {
          // 네트워크 오류 무시
        }
      }, 2000);

      pollRefs.current.set(job_id, interval);
    } catch (err) {
      updateJob(index, {
        status: "failed",
        error: err instanceof Error ? err.message : "업로드 실패",
        step: "오류",
      });
      checkAllDone();
    }
  };

  const updateJob = (index: number, updates: Partial<FileJob>) => {
    setJobs((prev) =>
      prev.map((j, i) => (i === index ? { ...j, ...updates } : j))
    );
  };

  const checkAllDone = () => {
    setJobs((prev) => {
      const allDone = prev.every(
        (j) => j.status === "completed" || j.status === "failed"
      );
      if (allDone) {
        const completed = prev.filter((j) => j.status === "completed").length;
        const failed = prev.filter((j) => j.status === "failed").length;
        if (failed === 0) {
          toast.success(`${completed}건 검토 완료!`);
        } else {
          toast.info(`완료 ${completed}건, 실패 ${failed}건`);
        }
        setIsRunning(false);

        // 1건만 완료되면 바로 상세로 이동
        if (completed === 1 && failed === 0) {
          const doneJob = prev.find((j) => j.status === "completed");
          if (doneJob?.jobId) {
            setTimeout(() => router.push(`/review/${doneJob.jobId}`), 1200);
          }
        } else {
          // 여러 건이면 목록으로 이동
          setTimeout(() => router.push("/review"), 1500);
        }
      }
      return prev;
    });
  };

  const completedCount = jobs.filter((j) => j.status === "completed").length;
  const totalJobs = jobs.length;

  return (
    <div className="max-w-[700px] mx-auto space-y-5 px-6 py-6 overflow-y-auto h-full">
      {/* Title */}
      <div>
        <h1 className="text-[16px] font-semibold">계약서 업로드</h1>
        <p className="text-[13px] text-muted-foreground mt-0.5">
          PDF 파일을 업로드하면 부가세·원천세를 자동 검토합니다 (최대{" "}
          {MAX_FILES}개)
        </p>
      </div>

      {/* Drop Zone */}
      {!isRunning && (
        <div
          {...getRootProps()}
          className={`border bg-white rounded px-6 py-10 text-center cursor-pointer transition-colors ${
            isDragActive
              ? "border-primary bg-primary/5"
              : "border-border hover:border-primary/40"
          }`}
        >
          <input {...getInputProps()} />
          <Upload className="h-8 w-8 mx-auto text-muted-foreground/50 mb-3" />
          <p className="text-[13px] font-medium">
            {isDragActive
              ? "여기에 놓으세요"
              : "PDF 파일을 드래그하거나 클릭 (복수 선택 가능)"}
          </p>
          <p className="text-[11px] text-muted-foreground mt-1">
            최대 {MAX_FILES}개, 각 50MB 이하
          </p>
        </div>
      )}

      {/* Selected Files — 업로드 전 */}
      {files.length > 0 && !isRunning && (
        <div className="bg-white border border-border rounded overflow-hidden">
          <div className="px-5 py-3 border-b border-border flex items-center justify-between bg-[#fafafa]">
            <span className="text-[13px] font-medium">
              선택된 파일 ({files.length}/{MAX_FILES})
            </span>
            <button
              onClick={() => setFiles([])}
              className="text-[12px] text-muted-foreground hover:text-foreground cursor-pointer"
            >
              전체 삭제
            </button>
          </div>
          <div className="divide-y divide-border max-h-[300px] overflow-y-auto">
            {files.map((f, i) => (
              <div
                key={`${f.name}-${i}`}
                className="px-5 py-2.5 flex items-center justify-between"
              >
                <div className="flex items-center gap-3">
                  <FileText className="w-4 h-4 text-primary shrink-0" />
                  <div>
                    <p className="text-[13px]">{f.name}</p>
                    <p className="text-[11px] text-muted-foreground">
                      {(f.size / 1024 / 1024).toFixed(1)} MB
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => removeFile(i)}
                  className="text-muted-foreground/40 hover:text-foreground cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Start Button */}
      {files.length > 0 && !isRunning && (
        <Button onClick={handleSubmit} className="w-full cursor-pointer" size="lg">
          {files.length}건 세무 검토 시작
        </Button>
      )}

      {/* Progress — 진행 중 */}
      {jobs.length > 0 && (
        <div className="bg-white border border-border rounded overflow-hidden">
          <div className="px-5 py-3 border-b border-border flex items-center justify-between bg-[#fafafa]">
            <span className="text-[13px] font-medium">
              검토 진행 상태
            </span>
            <span className="text-[12px] text-muted-foreground">
              {completedCount}/{totalJobs} 완료
            </span>
          </div>
          <div className="divide-y divide-border max-h-[400px] overflow-y-auto">
            {jobs.map((job, i) => (
              <div key={i} className="px-5 py-3">
                <div className="flex items-center gap-3 mb-1.5">
                  {job.status === "completed" ? (
                    <CheckCircle2 className="w-4 h-4 text-green-600 shrink-0" />
                  ) : job.status === "failed" ? (
                    <XCircle className="w-4 h-4 text-[#E8400C] shrink-0" />
                  ) : (
                    <Loader2 className="w-4 h-4 text-primary animate-spin shrink-0" />
                  )}
                  <span className="text-[13px] flex-1 truncate">
                    {job.file.name}
                  </span>
                  <span
                    className={`text-[12px] font-medium tabular-nums ${
                      job.status === "completed"
                        ? "text-green-600"
                        : job.status === "failed"
                          ? "text-[#E8400C]"
                          : "text-primary"
                    }`}
                  >
                    {job.status === "completed"
                      ? "완료"
                      : job.status === "failed"
                        ? "실패"
                        : `${job.progress}%`}
                  </span>
                </div>
                {job.status === "processing" && (
                  <Progress value={job.progress} className="h-1" />
                )}
                {job.status === "failed" && job.error && (
                  <p className="text-[11px] text-[#E8400C] mt-1 truncate">
                    {job.error}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
