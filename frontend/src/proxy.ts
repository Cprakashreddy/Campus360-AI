import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { sanitizeRedirectPath } from "@/lib/auth/redirect";

const SESSION_COOKIE_NAME = "campus360_session";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSessionCookie = Boolean(request.cookies.get(SESSION_COOKIE_NAME)?.value);

  if (hasSessionCookie) {
    return NextResponse.next();
  }

  const intendedTarget = `${pathname}${search || ""}`;

  if (pathname.startsWith("/management")) {
    const safeNext = sanitizeRedirectPath(intendedTarget, "/management", ["/management"]);
    const loginUrl = new URL("/login/management", request.url);
    loginUrl.searchParams.set("next", safeNext);
    return NextResponse.redirect(loginUrl);
  }

  if (pathname.startsWith("/student") || pathname.startsWith("/report")) {
    const safeNext = sanitizeRedirectPath(intendedTarget, "/student", ["/student", "/report/"]);
    const loginUrl = new URL("/login/student", request.url);
    loginUrl.searchParams.set("next", safeNext);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/student/:path*", "/management/:path*", "/report/:path*"],
};
