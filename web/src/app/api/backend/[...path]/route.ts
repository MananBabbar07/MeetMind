import { NextRequest, NextResponse } from "next/server";
import { backendBaseUrl } from "@/lib/server-env";

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<NextResponse> {
  const { path } = await context.params;
  const search = request.nextUrl.search;
  const targetUrl = `${backendBaseUrl()}/${path.join("/")}${search}`;
  const headers = new Headers();
  const auth = request.headers.get("Authorization");
  if (auth) {
    headers.set("Authorization", auth);
  }
  const contentType = request.headers.get("Content-Type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  const reqId = request.headers.get("X-Request-ID");
  if (reqId) {
    headers.set("X-Request-ID", reqId);
  }

  const hasBody = !["GET", "HEAD"].includes(request.method);
  const body = hasBody ? await request.arrayBuffer() : undefined;
  const upstream = await fetch(targetUrl, {
    method: request.method,
    headers,
    body,
  });

  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204 });
  }
  const responseHeaders = new Headers();
  const respType = upstream.headers.get("Content-Type");
  if (respType) {
    responseHeaders.set("Content-Type", respType);
  }
  const respReqId = upstream.headers.get("X-Request-ID");
  if (respReqId) {
    responseHeaders.set("X-Request-ID", respReqId);
  }
  const data = await upstream.arrayBuffer();
  return new NextResponse(data, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export { proxy as DELETE, proxy as GET, proxy as PATCH, proxy as POST, proxy as PUT };
