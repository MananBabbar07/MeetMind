export const REFRESH_COOKIE_NAME = "meetmind_refresh";

export function backendBaseUrl(): string {
  return (process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000").replace(/\/$/, "");
}

export function isSecureCookie(): boolean {
  return process.env.COOKIE_SECURE === "true";
}
