import { Cpu, Database, Globe, Lock } from "lucide-react";

const PILLARS = [
  {
    icon: Cpu,
    title: "Local Open-Source AI Pipeline",
    description:
      "Uses Scikit-learn TF-IDF classifiers, cosine similarity duplicate detection, and optional LangGraph orchestration without paid external AI APIs.",
  },
  {
    icon: Database,
    title: "PostgreSQL-Ready SQLAlchemy ORM",
    description:
      "Runs zero-setup on SQLite in development with explicit naming conventions and UTC timestamps designed for direct PostgreSQL migration.",
  },
  {
    icon: Globe,
    title: "Configurable Smartphone QR URLs",
    description:
      "QR destinations read PUBLIC_APP_BASE_URL from environment configuration and explicitly prevent hardcoded localhost links.",
  },
  {
    icon: Lock,
    title: "Separated Demo & Production Auth",
    description:
      "Synthetic student records stay isolated in demo mode; production enforces institutional verification, RBAC checks, and rate limiting.",
  },
] as const;

export function ArchitectureSection() {
  return (
    <section id="architecture" className="bg-white py-16 sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            Engineering & Security Foundations
          </p>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
            Built for Practical Campus Adoption
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
            Every layer uses free, open-source runtime technologies with modular service
            boundaries ready for college IT deployment.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {PILLARS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="rounded-xl border border-slate-200 bg-slate-50/50 p-5"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-white">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="mt-4 text-base font-bold text-navy-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
