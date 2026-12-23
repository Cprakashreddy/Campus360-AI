"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Cpu,
  Database,
  FileSpreadsheet,
  Info,
  Loader2,
  RefreshCw,
} from "lucide-react";

import { ManagementShell } from "@/components/management/ManagementShell";

const AiInsightsChartsGrid = dynamic(() => import("./AiInsightsChartsGrid"), {
  ssr: false,
});
import {
  fetchAiMetricsReport,
  fetchAiModelsReadiness,
  fetchAiOperationalStats,
  fetchAnonymizedFeedbackExportPreview,
} from "@/lib/api/ai";
import type {
  AIMetricsReport,
  AIModelReadiness,
  AIOperationalStats,
  AnonymizedFeedbackExportPreview,
} from "@/types/ai";

function formatPct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "N/A";
  return `${(value * 100).toFixed(1)}%`;
}

function AiInsightsContent() {
  const [readiness, setReadiness] = useState<AIModelReadiness | null>(null);
  const [metricsRes, setMetricsRes] = useState<AIMetricsReport | null>(null);
  const [stats, setStats] = useState<AIOperationalStats | null>(null);
  const [exportPreview, setExportPreview] =
    useState<AnonymizedFeedbackExportPreview | null>(null);
  const [showExport, setShowExport] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function reloadAll() {
    setLoading(true);
    setError("");
    try {
      const [mRes, rRes, sRes] = await Promise.all([
        fetchAiModelsReadiness(),
        fetchAiMetricsReport(),
        fetchAiOperationalStats(),
      ]);
      setReadiness(mRes);
      setMetricsRes(rRes);
      setStats(sRes);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load AI model telemetry."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchAiModelsReadiness(),
      fetchAiMetricsReport(),
      fetchAiOperationalStats(),
    ])
      .then(([mRes, rRes, sRes]) => {
        if (!active) return;
        setReadiness(mRes);
        setMetricsRes(rRes);
        setStats(sRes);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Unable to load AI model telemetry."
        );
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleToggleExportPreview() {
    if (showExport) {
      setShowExport(false);
      return;
    }
    try {
      const preview = await fetchAnonymizedFeedbackExportPreview();
      setExportPreview(preview);
      setShowExport(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to fetch feedback preview.");
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-3 rounded-xl border border-slate-200 bg-white py-16 text-sm font-medium text-navy-900 shadow-xs">
        <Loader2 className="h-5 w-5 animate-spin text-blue-700" aria-hidden="true" />
        Loading local AI model registry, evaluation report, and telemetry...
      </div>
    );
  }

  const report = metricsRes?.report_available ? metricsRes.report : null;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          Verified CPU-only ML model status, synthetic evaluation benchmarks, and live database human-review telemetry.
        </p>
        <button
          type="button"
          onClick={() => void reloadAll()}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh Telemetry
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs font-semibold text-red-900"
        >
          {error}
        </div>
      )}

      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
        <div>
          <p className="font-bold">Synthetic Benchmark Disclaimer</p>
          <p className="mt-0.5 leading-relaxed">
            {report?.evaluation_disclaimer ||
              "Offline accuracy, precision, recall, F1, and duplicate metrics come from synthetic scenario splits and independently authored synthetic examples — never real college records. Validate live institutional complaints continuously before relying on predictions."}
          </p>
        </div>
      </div>

      {stats && (
        <section className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Live Database Operational AI Telemetry
          </h2>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
            {[
              { label: "Complaints Analyzed", value: stats.total_analyzed },
              { label: "Completed Runs", value: stats.completed_analyses },
              { label: "Fallback / Partial", value: stats.fallback_or_partial },
              { label: "Failed Runs", value: stats.failed_analyses },
              { label: "Pending Analyses", value: stats.pending_analyses },
              { label: "Low Confidence", value: stats.low_confidence_count },
              {
                label: "Acceptance Rate",
                value:
                  stats.acceptance_rate_percent !== null
                    ? `${stats.acceptance_rate_percent}%`
                    : "N/A",
              },
              {
                label: "Override Rate",
                value:
                  stats.override_rate_percent !== null
                    ? `${stats.override_rate_percent}%`
                    : "N/A",
              },
              {
                label: "Confirmed / Rejected Dups",
                value: `${stats.confirmed_duplicate_links} / ${stats.rejected_duplicate_links}`,
              },
              {
                label: "Avg CPU Latency",
                value:
                  stats.avg_inference_latency_ms !== null
                    ? `${stats.avg_inference_latency_ms} ms`
                    : "N/A",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {item.label}
                </p>
                <p className="mt-1.5 text-2xl font-bold text-navy-900">{item.value}</p>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs">
            <div className="flex flex-wrap items-center gap-4 text-slate-700">
              <span>
                Human Reviewed:{" "}
                <strong className="text-navy-900">{stats.human_reviewed_count}</strong>
              </span>
              <span>
                Overrides Recorded:{" "}
                <strong className="text-navy-900">{stats.override_count}</strong>
                {stats.override_rate_percent !== null
                  ? ` (${stats.override_rate_percent}%)`
                  : ""}
              </span>
              <span>
                Anonymized Feedback Export Ready:{" "}
                <strong className="text-navy-900">
                  {stats.anonymized_export_ready_count}
                </strong>{" "}
                (excludes PII &amp; sensitive tickets)
              </span>
            </div>
            <button
              type="button"
              onClick={() => void handleToggleExportPreview()}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 font-semibold text-navy-900 hover:bg-slate-100"
            >
              <FileSpreadsheet className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
              {showExport ? "Hide Anonymized Feedback Preview" : "Preview Anonymized Feedback Export"}
            </button>
          </div>

          {showExport && exportPreview && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <h3 className="text-xs font-bold uppercase tracking-wider text-navy-900">
                Anonymized Non-Sensitive Retraining Records ({exportPreview.count})
              </h3>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Run offline retraining manually via{" "}
                <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
                  python -m scripts.train_models
                </code>
                . Live corrections never auto-retrain in production.
              </p>
              {exportPreview.records.length === 0 ? (
                <p className="mt-2 text-xs text-slate-500">
                  No non-sensitive human-reviewed feedback records yet.
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Title</th>
                        <th className="px-3 py-2">Verified Category</th>
                        <th className="px-3 py-2">Verified Priority</th>
                        <th className="px-3 py-2">Model Version</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {exportPreview.records.slice(0, 20).map((row, idx) => (
                        <tr key={`${row.title}-${idx}`}>
                          <td className="px-3 py-2 font-medium text-navy-900">
                            {row.title}
                          </td>
                          <td className="px-3 py-2">{row.final_category}</td>
                          <td className="px-3 py-2 uppercase">{row.final_priority}</td>
                          <td className="px-3 py-2 font-mono text-[11px]">
                            {row.model_version}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {readiness && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-navy-900">
                <Brain className="h-4 w-4 text-blue-700" aria-hidden="true" />
                Artifact Registry Status
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  readiness.category_ready && readiness.priority_ready
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-amber-50 text-amber-800"
                }`}
              >
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                {readiness.model_version}
              </span>
            </div>
            <dl className="mt-3 space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-500">Category Classifier</dt>
                <dd className="font-semibold text-navy-900">
                  {readiness.category_ready
                    ? readiness.manifest.category_selected_model || "Ready"
                    : "Not Loaded"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Priority Classifier</dt>
                <dd className="font-semibold text-navy-900">
                  {readiness.priority_ready
                    ? readiness.manifest.priority_selected_model || "Ready"
                    : "Not Loaded"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Confidence Gate</dt>
                <dd className="font-mono text-navy-900">
                  {readiness.confidence_threshold.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Trained At (UTC)</dt>
                <dd className="font-mono text-[11px] text-slate-700">
                  {readiness.manifest.trained_at_utc
                    ? new Date(readiness.manifest.trained_at_utc).toLocaleString()
                    : "N/A"}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-1.5 text-xs font-bold text-navy-900">
              <Cpu className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Duplicate Similarity Engine
            </div>
            <dl className="mt-3 space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-500">Active Engine</dt>
                <dd className="font-mono font-semibold text-navy-900">
                  {readiness.duplicate_active_engine}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Dense Embeddings Cached</dt>
                <dd className="font-semibold text-navy-900">
                  {readiness.sentence_transformers_cached ? "Yes" : "No (TF-IDF Fallback)"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Dense Threshold</dt>
                <dd className="font-mono text-navy-900">
                  {readiness.duplicate_threshold.toFixed(2)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">TF-IDF Fallback Threshold</dt>
                <dd className="font-mono text-navy-900">
                  {readiness.fallback_duplicate_threshold.toFixed(2)}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-1.5 text-xs font-bold text-navy-900">
              <Database className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Training Dataset &amp; Latency
            </div>
            <dl className="mt-3 space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-500">Dataset Version</dt>
                <dd className="font-mono text-navy-900">
                  {readiness.manifest.dataset_version || "N/A"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Splits (Train / Val / Test / Indep)</dt>
                <dd className="font-mono text-navy-900">
                  {readiness.manifest.training_samples ?? 0} /{" "}
                  {readiness.manifest.validation_samples ?? 0} /{" "}
                  {readiness.manifest.test_samples ?? 0} /{" "}
                  {readiness.manifest.independent_eval_samples ?? 0}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Category CPU Latency (p50 / p95)</dt>
                <dd className="font-mono text-navy-900">
                  {report
                    ? `${report.cpu_latency_benchmark.category_p50_ms}ms / ${report.cpu_latency_benchmark.category_p95_ms}ms`
                    : "N/A"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Priority CPU Latency (p50 / p95)</dt>
                <dd className="font-mono text-navy-900">
                  {report
                    ? `${report.cpu_latency_benchmark.priority_p50_ms}ms / ${report.cpu_latency_benchmark.priority_p95_ms}ms`
                    : "N/A"}
                </dd>
              </div>
            </dl>
          </div>
        </section>
      )}

      {report && (
        <div className="space-y-6">
          <AiInsightsChartsGrid report={report} />

          <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-bold text-navy-900">
                Validation Model Selection Comparison (Synthetic Validation Split)
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Models compared before evaluating final held-out test and independent sets.
              </p>
              <div className="mt-4 space-y-4">
                <div>
                  <p className="mb-1.5 text-xs font-semibold text-navy-900">
                    Category Classification (Selected:{" "}
                    {report.model_comparison_validation.category_selected})
                  </p>
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Model</th>
                        <th className="px-3 py-2">Val Accuracy</th>
                        <th className="px-3 py-2">Val Macro F1</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {report.model_comparison_validation.category.map((m) => (
                        <tr key={m.model_name}>
                          <td className="px-3 py-2 font-medium text-navy-900">
                            {m.model_name}
                          </td>
                          <td className="px-3 py-2 font-mono">{formatPct(m.val_accuracy)}</td>
                          <td className="px-3 py-2 font-mono">{formatPct(m.val_macro_f1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div>
                  <p className="mb-1.5 text-xs font-semibold text-navy-900">
                    Priority Classification (Selected:{" "}
                    {report.model_comparison_validation.priority_selected})
                  </p>
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Model</th>
                        <th className="px-3 py-2">Val Accuracy</th>
                        <th className="px-3 py-2">Val Macro F1</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {report.model_comparison_validation.priority.map((m) => (
                        <tr key={m.model_name}>
                          <td className="px-3 py-2 font-medium text-navy-900">
                            {m.model_name}
                          </td>
                          <td className="px-3 py-2 font-mono">{formatPct(m.val_accuracy)}</td>
                          <td className="px-3 py-2 font-mono">{formatPct(m.val_macro_f1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-bold text-navy-900">
                Held-Out &amp; Independent Synthetic Evaluation Scores
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Scenario-disjoint synthetic held-out split (n=
                {report.category_held_out_test.samples}) vs independently authored scenarios (n=
                {report.category_independent_eval.samples}).
              </p>

              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Benchmark Suite</th>
                      <th className="px-3 py-2">Accuracy</th>
                      <th className="px-3 py-2">Macro Prec</th>
                      <th className="px-3 py-2">Macro Rec</th>
                      <th className="px-3 py-2">Macro F1</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {[
                      { name: "Category (Held-Out Test)", block: report.category_held_out_test },
                      {
                        name: "Category (Independent Set)",
                        block: report.category_independent_eval,
                      },
                      ...(report.category_locked_final_eval
                        ? [
                            {
                              name: "Category (Locked Final Eval)",
                              block: report.category_locked_final_eval,
                            },
                          ]
                        : []),
                      { name: "Priority (Held-Out Test)", block: report.priority_held_out_test },
                      {
                        name: "Priority (Independent Set)",
                        block: report.priority_independent_eval,
                      },
                      ...(report.priority_locked_final_eval
                        ? [
                            {
                              name: "Priority (Locked Final Eval)",
                              block: report.priority_locked_final_eval,
                            },
                          ]
                        : []),
                    ].map((row) => (
                      <tr key={row.name}>
                        <td className="px-3 py-2 font-semibold text-navy-900">
                          {row.name}
                        </td>
                        <td className="px-3 py-2 font-mono">{formatPct(row.block.accuracy)}</td>
                        <td className="px-3 py-2 font-mono">
                          {formatPct(row.block.macro_precision)}
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {formatPct(row.block.macro_recall)}
                        </td>
                        <td className="px-3 py-2 font-mono font-semibold text-blue-700">
                          {formatPct(row.block.macro_f1)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <h4 className="mt-5 mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                Multilingual Language Breakdown (Category)
              </h4>
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Language</th>
                    <th className="px-3 py-2">Test Acc (F1)</th>
                    <th className="px-3 py-2">Independent Acc (F1)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {Object.keys(report.category_language_breakdown_test).map((lang) => {
                    const t = report.category_language_breakdown_test[lang];
                    const ind = report.category_language_breakdown_independent[lang];
                    return (
                      <tr key={lang}>
                        <td className="px-3 py-2 font-mono font-semibold text-navy-900">
                          {lang}
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {formatPct(t?.accuracy)} ({formatPct(t?.macro_f1)}) n={t?.samples}
                        </td>
                        <td className="px-3 py-2 font-mono">
                          {ind
                            ? `${formatPct(ind.accuracy)} (${formatPct(ind.macro_f1)}) n=${ind.samples}`
                            : "N/A"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-bold text-navy-900">
                Duplicate Similarity Threshold Sweep ({report.duplicate_detection_eval.engine_evaluated})
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Measured on {report.duplicate_detection_eval.total_pairs} labeled pairs (
                {report.duplicate_detection_eval.positive_pairs} duplicate /{" "}
                {report.duplicate_detection_eval.negative_pairs} non-duplicate).
              </p>
              {report.duplicate_detection_eval.dense_sentence_transformer_eval?.available && (
                <div className="mt-3 rounded-lg border border-blue-200 bg-blue-50/70 px-3 py-2 text-[11px] text-slate-700">
                  <span className="font-semibold text-navy-900">
                    Dense Multilingual Benchmark (
                    {report.duplicate_detection_eval.dense_sentence_transformer_eval.model_name}):
                  </span>{" "}
                  Load{" "}
                  {report.duplicate_detection_eval.dense_sentence_transformer_eval.model_load_ms}ms,{" "}
                  Query p50/p95{" "}
                  {report.duplicate_detection_eval.dense_sentence_transformer_eval.single_query_p50_ms}
                  ms /{" "}
                  {report.duplicate_detection_eval.dense_sentence_transformer_eval.single_query_p95_ms}
                  ms
                  {report.duplicate_detection_eval.dense_sentence_transformer_eval.rss_delta_mb != null
                    ? `, Process RAM +${report.duplicate_detection_eval.dense_sentence_transformer_eval.rss_delta_mb} MB`
                    : ""}
                  . Recommended threshold:{" "}
                  {report.duplicate_detection_eval.dense_sentence_transformer_eval.recommended_dense_threshold?.toFixed(2)}
                  .
                </div>
              )}
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Threshold</th>
                      <th className="px-3 py-2">Precision</th>
                      <th className="px-3 py-2">Recall</th>
                      <th className="px-3 py-2">F1</th>
                      <th className="px-3 py-2">Accuracy</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.duplicate_detection_eval.threshold_sweep.map((pt) => {
                      const optThresh =
                        report.duplicate_detection_eval.dense_sentence_transformer_eval
                          ?.available
                          ? report.duplicate_detection_eval
                              .dense_sentence_transformer_eval
                              .recommended_dense_threshold ?? 0.6
                          : report.duplicate_detection_eval.recommended_fallback_threshold;
                      const isOptimal = Math.abs(pt.threshold - optThresh) < 0.005;
                      return (
                        <tr
                          key={pt.threshold}
                          className={
                            isOptimal ? "bg-blue-50/70 font-semibold" : ""
                          }
                        >
                          <td className="px-3 py-2 font-mono">
                            {pt.threshold.toFixed(2)}
                            {isOptimal ? " (recommended)" : ""}
                          </td>
                          <td className="px-3 py-2 font-mono">{formatPct(pt.precision)}</td>
                          <td className="px-3 py-2 font-mono">{formatPct(pt.recall)}</td>
                          <td className="px-3 py-2 font-mono">{formatPct(pt.f1)}</td>
                          <td className="px-3 py-2 font-mono">{formatPct(pt.accuracy)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="text-sm font-bold text-navy-900">
                Priority Held-Out Confusion Matrix (4&times;4)
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Rows = Ground truth, Columns = Predicted priority before deterministic safety-floor override.
              </p>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full border-collapse text-center text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase text-slate-600">
                      <th className="px-3 py-2 text-left">True \ Pred</th>
                      {report.priority_held_out_test.labels.map((lbl) => (
                        <th key={lbl} className="px-3 py-2">
                          {lbl}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.priority_held_out_test.confusion_matrix.map((row, rIdx) => (
                      <tr key={report.priority_held_out_test.labels[rIdx]}>
                        <td className="px-3 py-2 text-left font-semibold uppercase text-navy-900">
                          {report.priority_held_out_test.labels[rIdx]}
                        </td>
                        {row.map((val, cIdx) => (
                          <td
                            key={cIdx}
                            className={`px-3 py-2 font-mono ${
                              rIdx === cIdx
                                ? "bg-blue-50 font-bold text-blue-900"
                                : "text-slate-700"
                            }`}
                          >
                            {val}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50/50 p-3 text-[11px] text-slate-700">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-700" aria-hidden="true" />
                <span>
                  Deterministic safety keywords (&quot;fire&quot;, &quot;electric shock&quot;, &quot;harassment&quot;, etc.) enforce a minimum CRITICAL/HIGH floor at runtime even if the raw text classifier predicts lower priority.
                </span>
              </div>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h3 className="text-sm font-bold text-navy-900">
              Category Held-Out Test Confusion Matrix (12&times;12)
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">
              Rows = True synthetic category, Columns = Predicted synthetic category (n={report.category_held_out_test.samples}).
            </p>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full border-collapse text-center text-[11px]">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
                    <th className="px-2 py-2 text-left">True \ Pred</th>
                    {report.category_held_out_test.labels.map((lbl) => (
                      <th key={lbl} className="min-w-[64px] px-1.5 py-2" title={lbl}>
                        {lbl.split(" ")[0]}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.category_held_out_test.confusion_matrix.map((row, rIdx) => (
                    <tr key={report.category_held_out_test.labels[rIdx]}>
                      <td className="whitespace-nowrap px-2 py-1.5 text-left font-semibold text-navy-900">
                        {report.category_held_out_test.labels[rIdx]}
                      </td>
                      {row.map((val, cIdx) => (
                        <td
                          key={cIdx}
                          className={`px-1.5 py-1.5 font-mono ${
                            rIdx === cIdx
                              ? "bg-blue-100 font-bold text-navy-900"
                              : val > 0
                                ? "bg-slate-50 text-slate-700"
                                : "text-slate-300"
                          }`}
                        >
                          {val}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

export function ManagementAiInsightsClient() {
  return (
    <ManagementShell
      title="AI Models, Evaluation & Operational Telemetry"
      subtitle="CPU-only local classification, priority routing guardrails, duplicate thresholds, and audited human feedback."
    >
      {() => <AiInsightsContent />}
    </ManagementShell>
  );
}
