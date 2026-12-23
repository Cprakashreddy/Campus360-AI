import { QrCode, ShieldCheck, Wrench } from "lucide-react";

const PILLARS = [
  {
    icon: QrCode,
    step: "01",
    title: "Scan Facility QR",
    description:
      "Every classroom, laboratory, and campus space carries a unique QR code pointing to a configurable smartphone-accessible URL.",
  },
  {
    icon: ShieldCheck,
    step: "02",
    title: "Verify & Report with AI",
    description:
      "Students verify identity beyond roll number alone, attach optional photo evidence, and receive local AI classification and duplicate checks.",
  },
  {
    icon: Wrench,
    step: "03",
    title: "Route, Resolve & Review",
    description:
      "Complaints route directly to Management and maintenance departments; students track status live and submit resolution feedback.",
  },
] as const;

const TEN_STEPS = [
  "Every classroom, laboratory, and facility receives a unique QR code.",
  "Student scans the location QR code using any smartphone camera.",
  "System retrieves the registered block, floor, and room from SQLAlchemy.",
  "Student enters their college roll number on the mobile-first prompt.",
  "Backend verifies the roll number plus secondary credential (never roll alone).",
  "Verified student submits complaint details with optional image evidence.",
  "Local AI classifies category, recommends priority, and flags duplicates.",
  "System routes the ticket to Management and the responsible department.",
  "Management reviews the queue, assigns ownership, and updates resolution status.",
  "Student tracks resolution progress and submits post-resolution feedback.",
] as const;

export function WorkflowSection() {
  return (
    <section id="workflow" className="border-b border-slate-200 bg-slate-50 py-16 sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            End-to-End Operational Flow
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
            From QR Scan to Verified Resolution
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
            Built around physical location context and verifiable student identity so
            campus maintenance teams receive actionable, deduplicated tickets.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
          {PILLARS.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <div
                key={pillar.step}
                className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
              >
                <div className="flex items-center justify-between">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <span className="font-mono text-xs font-bold text-slate-400">
                    STAGE {pillar.step}
                  </span>
                </div>
                <h3 className="mt-4 text-lg font-bold text-navy-900">{pillar.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {pillar.description}
                </p>
              </div>
            );
          })}
        </div>

        <div className="mt-10 rounded-xl border border-slate-200 bg-white p-6 sm:p-8">
          <div className="flex flex-col justify-between gap-2 border-b border-slate-200 pb-4 sm:flex-row sm:items-center">
            <h3 className="text-base font-bold text-navy-900">
              10-Step Core Complaint Lifecycle
            </h3>
            <span className="text-xs font-medium text-slate-500">
              End-to-End Operational Lifecycle
            </span>
          </div>

          <ol className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            {TEN_STEPS.map((description, index) => (
              <li
                key={description}
                className="flex items-start gap-3.5 rounded-lg border border-slate-100 bg-slate-50/70 p-3.5"
              >
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-navy-900 font-mono text-xs font-bold text-white">
                  {index + 1}
                </span>
                <span className="text-sm leading-snug text-slate-700">{description}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
