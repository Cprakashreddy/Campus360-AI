/**
 * Validate post-login redirect destinations strictly to prevent open redirects.
 */
export function sanitizeRedirectPath(
  rawNext: string | null | undefined,
  fallback: string,
  allowedPrefixes: readonly string[]
): string {
  if (!rawNext) {
    return fallback;
  }

  let candidate = rawNext.trim();
  try {
    candidate = decodeURIComponent(candidate);
  } catch {
    return fallback;
  }

  // Block absolute URLs, protocol-relative URLs, backslashes, and control characters.
  if (
    !candidate.startsWith("/") ||
    candidate.startsWith("//") ||
    candidate.includes("\\") ||
    candidate.includes("://") ||
    /[\x00-\x1f\x7f]/.test(candidate)
  ) {
    return fallback;
  }

  const normalizedPath = candidate.split("?")[0]?.split("#")[0] || "";
  const matchesAllowed = allowedPrefixes.some(
    (prefix) => normalizedPath === prefix || normalizedPath.startsWith(prefix)
  );

  return matchesAllowed ? candidate : fallback;
}
