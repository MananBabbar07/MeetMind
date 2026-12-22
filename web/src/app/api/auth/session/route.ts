import { NextRequest, NextResponse } from "next/server";
import { backendBaseUrl, isSecureCookie, REFRESH_COOKIE_NAME } from "@/lib/server-env";

interface TokenPair {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

export async function GET(request: NextRequest): Promise<NextResponse> {
  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;
  if (!refreshToken) {
    return NextResponse.json({ authenticated: false }, { status: 401 });
  }
  const refreshResp = await fetch(`${backendBaseUrl()}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!refreshResp.ok) {
    const fail = NextResponse.json({ authenticated: false }, { status: 401 });
    fail.cookies.delete(REFRESH_COOKIE_NAME);
    return fail;
  }
  const pair = (await refreshResp.json()) as TokenPair;
  const meResp = await fetch(`${backendBaseUrl()}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${pair.access_token}` },
  });
  if (!meResp.ok) {
    const fail = NextResponse.json({ authenticated: false }, { status: 401 });
    fail.cookies.delete(REFRESH_COOKIE_NAME);
    return fail;
  }
  const mePayload = (await meResp.json()) as Record<string, unknown>;
  const response = NextResponse.json({
    ...mePayload,
    access_token: pair.access_token,
  });
  response.cookies.set(REFRESH_COOKIE_NAME, pair.refresh_token, {
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureCookie(),
    path: "/",
    maxAge: 60 * 60 * 24 * 7,
  });
  return response;
}
