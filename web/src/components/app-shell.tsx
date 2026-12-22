"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, MessageSquare, Mic, Moon, Radio, Shield, Sun, Users } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { useTheme } from "@/components/theme-provider";
import { Button } from "@/components/ui/button";

export function AppShell({ children }: { children: React.ReactNode }): React.JSX.Element {
  const pathname = usePathname();
  const router = useRouter();
  const { user, memberships, activeOrgId, setActiveOrgId, logout, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();

  React.useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return <div className="flex min-h-screen items-center justify-center text-sm">Loading...</div>;
  }

  const navItems = [
    { href: "/meetings", label: "Meetings", icon: Mic },
    { href: "/live", label: "Live", icon: Radio },
    { href: "/ask", label: "Ask", icon: MessageSquare },
    { href: "/orgs", label: "Organization", icon: Users },
    { href: "/admin", label: "Admin", icon: Shield },
  ];

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-20 border-b border-border bg-card">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4">
          <div className="flex items-center gap-6">
            <Link href="/meetings" className="text-base font-bold tracking-tight">
              MeetMind
            </Link>
            <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = pathname.startsWith(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium ${
                      active ? "bg-muted text-foreground" : "text-muted-foreground hover:bg-muted"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>
          <div className="flex items-center gap-2">
            {memberships.length > 0 && (
              <select
                aria-label="Active organization"
                value={activeOrgId ?? ""}
                onChange={(event) => setActiveOrgId(event.target.value)}
                className="h-8 rounded-md border border-border bg-background px-2 text-xs"
              >
                {memberships.map((m) => (
                  <option key={m.org_id} value={m.org_id}>
                    {m.org_name} ({m.role})
                  </option>
                ))}
              </select>
            )}
            <Button
              variant="ghost"
              size="sm"
              aria-label="Toggle theme"
              onClick={toggleTheme}
              type="button"
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </Button>
            <span className="hidden text-xs text-muted-foreground sm:inline">{user.email}</span>
            <Button
              variant="outline"
              size="sm"
              type="button"
              onClick={() => void logout().then(() => router.replace("/login"))}
            >
              <LogOut className="mr-1 h-3.5 w-3.5" />
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl p-4 md:p-6">{children}</main>
    </div>
  );
}
