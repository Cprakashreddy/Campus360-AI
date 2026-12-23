import { INSTITUTION_BRAND } from "@/lib/branding";

interface CampusBrandMarkProps {
  subtitle?: string;
  variant?: "light" | "dark";
  size?: "sm" | "md";
}

export function CampusBrandMark({
  subtitle = INSTITUTION_BRAND.shortName,
  variant = "light",
  size = "md",
}: CampusBrandMarkProps) {
  const boxClass = size === "sm" ? "h-9 w-9 p-0.5" : "h-10 w-10 p-0.5";
  const titleColor = variant === "dark" ? "text-white" : "text-navy-900";
  const subColor = variant === "dark" ? "text-blue-200" : "text-slate-500";
  const frameClass =
    variant === "dark"
      ? "border-navy-700 bg-white shadow-xs"
      : "border-slate-200 bg-white shadow-xs";

  return (
    <span className="inline-flex items-center gap-2.5">
      <span
        className={`flex shrink-0 items-center justify-center overflow-hidden rounded-full border ${boxClass} ${frameClass}`}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={INSTITUTION_BRAND.logoPath}
          alt={`${INSTITUTION_BRAND.fullName} crest`}
          className="h-full w-full rounded-full object-contain"
        />
      </span>
      <span className="flex flex-col text-left">
        <span className={`text-sm font-bold tracking-tight sm:text-base ${titleColor}`}>
          {INSTITUTION_BRAND.platformName}
        </span>
        <span className={`text-[11px] font-medium tracking-wide ${subColor}`}>
          {subtitle}
        </span>
      </span>
    </span>
  );
}
