import { NextRequest, NextResponse } from "next/server";
import { backendBaseUrl, isSecureCookie, REFRESH_COOKIE_NAME } from "@/lib/server-env";

interface AuthTokensPayload {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

interface AuthResponsePayload {
  user: Record<string, unknown>;
  tokens: AuthTokensPayload;
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  const body = (await request.json()) as Record<string, unknown>;
  const upstream = await fetch(`${backendBaseUrl()}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = (await upstream.json()) as AuthResponsePayload | Record<string, unknown>;
  if (!upstream.ok) {
    return NextResponse.json(payload, { status: upstream.status });
  }
  const auth = payload as AuthResponsePayload;
  const response = NextResponse.json(
    {
      user: auth.user,
      access_token: auth.tokens.access_token,
      expires_in: auth.tokens.expires_in,
    },
    { status: 201 },
  );
  response.cookies.set(REFRESH_COOKIE_NAME, auth.tokens.refresh_token, {
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureCookie(),
    path: "/",
    maxAge: 60 * 60 * 24 * 7,
  });
  return response;
}
