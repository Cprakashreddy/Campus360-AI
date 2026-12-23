import { apiFetch } from "@/lib/api/client";
import type {
  AIAnalysisDetail,
  AIMetricsReport,
  AIModelReadiness,
  AIOperationalStats,
  AIReviewDecisionRequest,
  AnonymizedFeedbackExportPreview,
  DuplicateCenterResponse,
  DuplicateLinkActionRequest,
  StudentAISuggestCategoryRequest,
  StudentAISuggestCategoryResponse,
} from "@/types/ai";

export function suggestStudentCategory(
  payload: StudentAISuggestCategoryRequest
): Promise<StudentAISuggestCategoryResponse> {
  return apiFetch<StudentAISuggestCategoryResponse>("/api/v1/student/ai/suggest-category", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchAiModelsReadiness(): Promise<AIModelReadiness> {
  return apiFetch<AIModelReadiness>("/api/v1/management/ai/models");
}

export function fetchAiMetricsReport(): Promise<AIMetricsReport> {
  return apiFetch<AIMetricsReport>("/api/v1/management/ai/metrics");
}

export function fetchAiOperationalStats(): Promise<AIOperationalStats> {
  return apiFetch<AIOperationalStats>("/api/v1/management/ai/stats");
}

export function fetchAnonymizedFeedbackExportPreview(): Promise<AnonymizedFeedbackExportPreview> {
  return apiFetch<AnonymizedFeedbackExportPreview>(
    "/api/v1/management/ai/feedback-export"
  );
}

export function fetchComplaintAiAnalysis(
  complaintReference: string
): Promise<AIAnalysisDetail> {
  return apiFetch<AIAnalysisDetail>(
    `/api/v1/management/complaints/${encodeURIComponent(complaintReference)}/ai-analysis`
  );
}

export function rerunComplaintAiAnalysis(
  complaintReference: string
): Promise<AIAnalysisDetail> {
  return apiFetch<AIAnalysisDetail>(
    `/api/v1/management/complaints/${encodeURIComponent(complaintReference)}/ai-analysis/run`,
    {
      method: "POST",
      body: JSON.stringify({}),
    }
  );
}

export function reviewComplaintAiRecommendations(
  complaintReference: string,
  payload: AIReviewDecisionRequest
): Promise<AIAnalysisDetail> {
  return apiFetch<AIAnalysisDetail>(
    `/api/v1/management/complaints/${encodeURIComponent(complaintReference)}/ai-analysis/review`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function fetchComplaintDuplicates(
  complaintReference: string
): Promise<DuplicateCenterResponse> {
  return apiFetch<DuplicateCenterResponse>(
    `/api/v1/management/complaints/${encodeURIComponent(complaintReference)}/duplicates`
  );
}

export function submitDuplicateLinkDecision(
  complaintReference: string,
  payload: DuplicateLinkActionRequest
): Promise<DuplicateCenterResponse> {
  return apiFetch<DuplicateCenterResponse>(
    `/api/v1/management/complaints/${encodeURIComponent(complaintReference)}/duplicates`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
