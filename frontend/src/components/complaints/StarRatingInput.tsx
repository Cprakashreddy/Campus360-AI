"use client";

import { Star } from "lucide-react";

export function StarRatingInput({
  value,
  onChange,
  readOnly = false,
  size = "md",
}: {
  value: number;
  onChange?: (rating: number) => void;
  readOnly?: boolean;
  size?: "sm" | "md";
}) {
  const iconClass = size === "sm" ? "h-4 w-4" : "h-6 w-6";
  return (
    <div
      className="inline-flex items-center gap-1"
      role={readOnly ? "img" : "radiogroup"}
      aria-label={`Satisfaction rating: ${value} out of 5 stars`}
    >
      {[1, 2, 3, 4, 5].map((star) => {
        const filled = star <= value;
        if (readOnly) {
          return (
            <Star
              key={star}
              className={`${iconClass} ${
                filled ? "fill-amber-400 text-amber-500" : "text-slate-300"
              }`}
              aria-hidden="true"
            />
          );
        }
        return (
          <button
            key={star}
            type="button"
            role="radio"
            aria-checked={value === star}
            aria-label={`${star} star${star > 1 ? "s" : ""}`}
            onClick={() => onChange?.(star)}
            className="rounded p-0.5 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <Star
              className={`${iconClass} transition-colors ${
                filled
                  ? "fill-amber-400 text-amber-500"
                  : "text-slate-300 hover:text-amber-400"
              }`}
              aria-hidden="true"
            />
          </button>
        );
      })}
    </div>
  );
}
