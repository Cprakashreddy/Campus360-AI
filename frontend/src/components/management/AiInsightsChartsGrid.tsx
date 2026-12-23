"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { AIMetricsReport } from "@/types/ai";

type ReportPayload = NonNullable<AIMetricsReport["report"]>;

export default function AiInsightsChartsGrid({
  report,
}: {
  report: ReportPayload;
}) {
  const catComparisonData = report.model_comparison_validation.category.map((m) => ({
    model: m.model_name,
    accuracyPct: Number((m.val_accuracy * 100).toFixed(1)),
    macroF1Pct: Number((m.val_macro_f1 * 100).toFixed(1)),
  }));

  const prioComparisonData = report.model_comparison_validation.priority.map((m) => ({
    model: m.model_name,
    accuracyPct: Number((m.val_accuracy * 100).toFixed(1)),
    macroF1Pct: Number((m.val_macro_f1 * 100).toFixed(1)),
  }));

  const perCategoryData = Object.entries(report.category_held_out_test.per_class).map(
    ([cat, metrics]) => ({
      category: cat.split(" ")[0],
      fullCategory: cat,
      precisionPct: Number((metrics.precision * 100).toFixed(1)),
      recallPct: Number((metrics.recall * 100).toFixed(1)),
      f1Pct: Number((metrics.f1 * 100).toFixed(1)),
    })
  );

  const langData = Object.entries(report.category_language_breakdown_test).map(
    ([lang, t]) => {
      const ind = report.category_language_breakdown_independent[lang];
      return {
        language: lang,
        testAccPct: Number((t.accuracy * 100).toFixed(1)),
        indAccPct: ind ? Number((ind.accuracy * 100).toFixed(1)) : 0,
      };
    }
  );

  const confData = report.confidence_threshold_analysis_independent.map((pt) => ({
    threshold: pt.threshold.toFixed(2),
    coveragePct: Number((pt.coverage * 100).toFixed(1)),
    selectiveAccPct: Number((pt.selective_accuracy * 100).toFixed(1)),
  }));

  const dupSweepData = report.duplicate_detection_eval.threshold_sweep.map((pt) => ({
    threshold: pt.threshold.toFixed(2),
    precisionPct: Number((pt.precision * 100).toFixed(1)),
    recallPct: Number((pt.recall * 100).toFixed(1)),
    f1Pct: Number((pt.f1 * 100).toFixed(1)),
  }));

  return (
    <section className="space-y-4">
      <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
        Model Evaluation Visual Analytics (Synthetic Benchmarks)
      </h3>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Category Model Validation Comparison (%)
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            Selected: {report.model_comparison_validation.category_selected} (validation split).
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={catComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="accuracyPct" name="Val Accuracy %" fill="#0F294A" radius={[3, 3, 0, 0]} />
                <Bar dataKey="macroF1Pct" name="Val Macro F1 %" fill="#1D4ED8" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Priority Model Validation Comparison (%)
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            Selected: {report.model_comparison_validation.priority_selected} (validation split).
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={prioComparisonData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="accuracyPct" name="Val Accuracy %" fill="#0F294A" radius={[3, 3, 0, 0]} />
                <Bar dataKey="macroF1Pct" name="Val Macro F1 %" fill="#047857" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Per-Category Held-Out Precision &amp; Recall (%)
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            Scenario-disjoint synthetic test performance across all 12 complaint categories.
          </p>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perCategoryData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="precisionPct" name="Precision %" fill="#1D4ED8" radius={[2, 2, 0, 0]} />
                <Bar dataKey="recallPct" name="Recall %" fill="#047857" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Multilingual Evaluation Accuracy by Script / Mode (%)
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            English, Code-Mixed, Telugu Unicode script, and Romanized Telugu comparison.
          </p>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={langData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="language" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="testAccPct" name="Held-Out Test Acc %" fill="#0F294A" radius={[3, 3, 0, 0]} />
                <Bar dataKey="indAccPct" name="Independent Eval Acc %" fill="#0369A1" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Confidence Gate Coverage vs Selective Accuracy (%)
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            Selective accuracy reflects only items above the confidence threshold (35.4% covered at 0.55), not overall accuracy.
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={confData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="threshold" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 105]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="coveragePct" name="Covered Subset %" stroke="#1D4ED8" strokeWidth={2.5} />
                <Line type="monotone" dataKey="selectiveAccPct" name="Selective Accuracy %" stroke="#047857" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h4 className="text-sm font-bold text-navy-900">
            Duplicate Threshold Curve ({report.duplicate_detection_eval.engine_evaluated})
          </h4>
          <p className="mb-3 text-xs text-slate-500">
            Precision, Recall, and F1 across cosine similarity thresholds (160 evaluation pairs).
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dupSweepData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="threshold" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 105]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="precisionPct" name="Precision %" stroke="#0F294A" strokeWidth={2.5} />
                <Line type="monotone" dataKey="recallPct" name="Recall %" stroke="#D97706" strokeWidth={2.5} />
                <Line type="monotone" dataKey="f1Pct" name="F1 %" stroke="#1D4ED8" strokeWidth={2.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </section>
  );
}
