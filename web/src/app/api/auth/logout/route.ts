import { NextRequest, NextResponse } from "next/server";
import { backendBaseUrl, REFRESH_COOKIE_NAME } from "@/lib/server-env";

export async function POST(request: NextRequest): Promise<NextResponse> {
  const refreshToken = request.cookies.get(REFRESH_COOKIE_NAME)?.value;
  const authHeader = request.headers.get("Authorization");
  if (authHeader) {
    await fetch(`${backendBaseUrl()}/api/v1/auth/logout`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: authHeader,
      },
      body: JSON.stringify({ refresh_token: refreshToken ?? null }),
    }).catch(() => undefined);
  }
  const response = NextResponse.json({ message: "Logged out" });
  response.cookies.delete(REFRESH_COOKIE_NAME);
  return response;
}
