import { NextRequest, NextResponse } from "next/server";
import { backendBaseUrl, isSecureCookie, REFRESH_COOKIE_NAME } from "@/lib/server-env";

interface TokenPair {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;
  if (!refreshToken) {
    return NextResponse.json(
      { error: { code: "NO_REFRESH_COOKIE", message: "Not authenticated" } },
      { status: 401 },
    );
  }
  const upstream = await fetch(`${backendBaseUrl()}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!upstream.ok) {
    const fail = NextResponse.json(await upstream.json(), { status: upstream.status });
    fail.cookies.delete(REFRESH_COOKIE_NAME);
    return fail;
  }
  const pair = (await upstream.json()) as TokenPair;
  const response = NextResponse.json({
    access_token: pair.access_token,
    expires_in: pair.expires_in,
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
