"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";

import { fetchCurrentSession } from "@/lib/api/auth";
import { sanitizeRedirectPath } from "@/lib/auth/redirect";
import type { AuthSessionResponse, UserRole } from "@/types/auth";

interface GuardState {
  ready: boolean;
  session: AuthSessionResponse | null;
}

export function useProtectedSession(expectedRole: UserRole): GuardState {
  const router = useRouter();
  const pathname = usePathname();
  const [state, setState] = useState<GuardState>({ ready: false, session: null });

  useEffect(() => {
    let active = true;

    fetchCurrentSession()
      .then((session) => {
        if (!active) return;
        if (session.role !== expectedRole) {
          router.replace(session.role === "management" ? "/management" : "/student");
          return;
        }
        setState({ ready: true, session });
      })
      .catch(() => {
        if (!active) return;
        const allowedPrefixes =
          expectedRole === "management" ? ["/management"] : ["/student", "/report/"];
        const fallback = expectedRole === "management" ? "/management" : "/student";
        const safeNext = sanitizeRedirectPath(pathname, fallback, allowedPrefixes);
        const loginPath =
          expectedRole === "management" ? "/login/management" : "/login/student";
        router.replace(`${loginPath}?next=${encodeURIComponent(safeNext)}`);
      });

    return () => {
      active = false;
    };
  }, [expectedRole, pathname, router]);

  return state;
}
