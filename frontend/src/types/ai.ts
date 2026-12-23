import type { ComplaintCategory, ComplaintPriority } from "@/types/complaint";

export interface AlternativeCategorySuggestion {
  category: string;
  confidence: number;
}

export interface StudentAISuggestCategoryRequest {
  title: string;
  description: string;
  facility_code?: string;
}

export interface StudentAISuggestCategoryResponse {
  available: boolean;
  predicted_category: string | null;
  confidence: number | null;
  alternatives: AlternativeCategorySuggestion[];
  is_low_confidence: boolean;
  manual_review_message: string | null;
  safety_warning: string | null;
  model_version: string;
  message: string;
}

export interface FeatureContribution {
  feature: string;
  weight: number;
}

export interface DuplicateCandidateItem {
  complaint_id: number;
  complaint_reference: string;
  title: string;
  status: string;
  similarity_score: number;
  created_at: string;
}

export interface DuplicateLinkItem {
  id: number;
  primary_complaint_reference: string;
  related_complaint_reference: string;
  related_title: string;
  related_status: string;
  related_category: string;
  similarity_score: number;
  relationship_status: string;
  decision_notes: string | null;
  confirmed_by_display: string | null;
  updated_at: string;
}

export interface DuplicateCenterResponse {
  complaint_reference: string;
  engine: string;
  threshold_used: number;
  note: string;
  is_sensitive_excluded: boolean;
  candidates: DuplicateCandidateItem[];
  links: DuplicateLinkItem[];
}

export interface DuplicateLinkActionRequest {
  related_complaint_reference: string;
  action: "confirm" | "reject" | "unlink";
  similarity_score?: number;
  notes?: string;
}

export interface AIWorkflowTraceStep {
  node: string;
  status: string;
  duration_ms: number;
  detail: string;
}

export interface AIAnalysisDetail {
  complaint_reference: string;
  analysis_status: string;
  predicted_category: string | null;
  category_confidence: number | null;
  alternative_categories: AlternativeCategorySuggestion[];
  recommended_priority: ComplaintPriority | null;
  priority_confidence: number | null;
  recommended_department_id: number | null;
  recommended_department_name: string | null;
  department_explanation: string | null;
  extractive_summary: string | null;
  contributing_features: FeatureContribution[];
  safety_flags: {
    is_sensitive?: boolean;
    requires_immediate_attention?: boolean;
    minimum_priority?: string;
    matched_triggers?: string[];
    rule_reason?: string;
    emergency_disclaimer?: string;
    [key: string]: unknown;
  };
  duplicate_candidates: DuplicateCandidateItem[];
  duplicate_engine: string;
  duplicate_threshold: number;
  duplicate_note: string | null;
  is_low_confidence: boolean;
  manual_review_message: string | null;
  model_version: string | null;
  inference_latency_ms: number | null;
  error_message: string | null;
  execution_trace: AIWorkflowTraceStep[];
  human_reviewed: boolean;
  human_decision: string | null;
  reviewed_at: string | null;
  analyzed_at: string;
}

export interface AIReviewDecisionRequest {
  accept_category?: boolean;
  override_category?: ComplaintCategory | null;
  accept_priority?: boolean;
  override_priority?: ComplaintPriority | null;
  accept_department?: boolean;
  override_department_id?: number | null;
  apply_to_complaint?: boolean;
  correction_reason?: string;
  expected_version?: number;
}

export interface AIModelReadiness {
  category_ready: boolean;
  priority_ready: boolean;
  duplicate_tfidf_ready: boolean;
  sentence_transformers_cached: boolean;
  duplicate_active_engine: string;
  model_version: string;
  confidence_threshold: number;
  duplicate_threshold: number;
  fallback_duplicate_threshold: number;
  load_errors: string[];
  manifest: {
    model_version?: string;
    dataset_version?: string;
    trained_at_utc?: string;
    random_seed?: number;
    training_samples?: number;
    validation_samples?: number;
    test_samples?: number;
    independent_eval_samples?: number;
    category_selected_model?: string;
    priority_selected_model?: string;
    supported_categories?: string[];
    supported_languages?: string[];
    [key: string]: unknown;
  };
}

export interface ModelValidationScore {
  model_name: string;
  val_accuracy: number;
  val_macro_f1: number;
}

export interface ClassificationEvalBlock {
  samples: number;
  accuracy: number;
  macro_precision: number;
  macro_recall: number;
  macro_f1: number;
  mean_confidence: number;
  labels: string[];
  per_class: Record<
    string,
    {
      precision: number;
      recall: number;
      f1: number;
      support: number;
    }
  >;
  confusion_matrix: number[][];
}

export interface LanguageEvalEntry {
  samples: number;
  accuracy: number;
  macro_f1: number;
}

export interface DuplicateSweepPoint {
  threshold: number;
  precision: number;
  recall: number;
  f1: number;
  accuracy: number;
}

export interface ConfidenceSweepPoint {
  threshold: number;
  coverage: number;
  selective_accuracy: number;
  flagged_for_manual_review: number;
}

export interface AIMetricsReport {
  report_available: boolean;
  report: {
    evaluated_at_utc: string;
    evaluation_disclaimer: string;
    model_version: string;
    dataset_version: string;
    dataset_sizes: Record<string, number>;
    model_comparison_validation: {
      category: ModelValidationScore[];
      category_selected: string;
      priority: ModelValidationScore[];
      priority_selected: string;
    };
    category_held_out_test: ClassificationEvalBlock;
    category_independent_eval: ClassificationEvalBlock;
    category_locked_final_eval?: ClassificationEvalBlock;
    category_language_breakdown_test: Record<string, LanguageEvalEntry>;
    category_language_breakdown_independent: Record<string, LanguageEvalEntry>;
    priority_held_out_test: ClassificationEvalBlock;
    priority_independent_eval: ClassificationEvalBlock;
    priority_locked_final_eval?: ClassificationEvalBlock;
    confidence_threshold_analysis_independent: ConfidenceSweepPoint[];
    duplicate_detection_eval: {
      engine_evaluated: string;
      total_pairs: number;
      positive_pairs: number;
      negative_pairs: number;
      initial_experimental_threshold: number;
      recommended_fallback_threshold: number;
      tfidf_batch_160_pairs_ms?: number;
      threshold_sweep: DuplicateSweepPoint[];
      tfidf_fallback_sweep?: DuplicateSweepPoint[];
      dense_sentence_transformer_eval?: {
        available: boolean;
        model_name?: string;
        license?: string;
        model_load_ms?: number;
        batch_160_pairs_ms?: number;
        single_query_p50_ms?: number;
        single_query_p95_ms?: number;
        rss_before_mb?: number | null;
        rss_after_mb?: number | null;
        rss_delta_mb?: number | null;
        recommended_dense_threshold?: number;
        threshold_sweep?: DuplicateSweepPoint[];
      };
    };
    cpu_latency_benchmark: {
      samples_timed: number;
      category_p50_ms: number;
      category_p95_ms: number;
      priority_p50_ms: number;
      priority_p95_ms: number;
      duplicate_tfidf_p50_ms: number;
      duplicate_tfidf_p95_ms: number;
    };
  } | null;
}

export interface AIOperationalStats {
  total_analyzed: number;
  completed_analyses: number;
  fallback_or_partial: number;
  failed_analyses: number;
  pending_analyses: number;
  low_confidence_count: number;
  human_reviewed_count: number;
  accepted_count: number;
  override_count: number;
  acceptance_rate_percent: number | null;
  override_rate_percent: number | null;
  confirmed_duplicate_links: number;
  rejected_duplicate_links: number;
  avg_inference_latency_ms: number | null;
  feedback_records_count: number;
  anonymized_export_ready_count: number;
}

export interface AnonymizedFeedbackExportPreview {
  count: number;
  records: Array<{
    title: string;
    description: string;
    final_category: string;
    final_priority: string;
    model_version: string;
    data_source: string;
  }>;
}
