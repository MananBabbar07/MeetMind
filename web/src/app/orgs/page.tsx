"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";
import type { OrgItem, OrgMember } from "@/lib/types";

function OrgsContent(): React.JSX.Element {
  const { activeOrgId, setActiveOrgId, refreshSession } = useAuth();
  const queryClient = useQueryClient();
  const [orgName, setOrgName] = React.useState("");
  const [orgSlug, setOrgSlug] = React.useState("");
  const [inviteEmail, setInviteEmail] = React.useState("");
  const [inviteRole, setInviteRole] = React.useState<"admin" | "member" | "guest">("member");
  const [inviteResult, setInviteResult] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const membersQuery = useQuery({
    queryKey: ["members", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<OrgMember[]>(`/api/v1/orgs/${activeOrgId}/members`),
  });

  const createOrg = useMutation({
    mutationFn: () =>
      apiFetch<OrgItem>("/api/v1/orgs", {
        method: "POST",
        body: JSON.stringify({ name: orgName, slug: orgSlug }),
      }),
    onSuccess: async (org) => {
      setOrgName("");
      setOrgSlug("");
      setError(null);
      await refreshSession();
      setActiveOrgId(org.id);
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Create org failed"),
  });

  const invite = useMutation({
    mutationFn: () =>
      apiFetch<{ invite_token: string | null }>(`/api/v1/orgs/${activeOrgId}/invitations`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      }),
    onSuccess: (res) => {
      setInviteEmail("");
      setError(null);
      setInviteResult(res.invite_token ? `Invite token (local): ${res.invite_token}` : "Invited");
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Invite failed"),
  });

  const changeRole = useMutation({
    mutationFn: (payload: { userId: string; role: string }) =>
      apiFetch(`/api/v1/orgs/${activeOrgId}/members/${payload.userId}`, {
        method: "PATCH",
        body: JSON.stringify({ role: payload.role }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["members", activeOrgId] });
    },
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Organization</h1>
      {error && (
        <p role="alert" className="text-xs text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Create Organization</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Input
            placeholder="Name"
            value={orgName}
            onChange={(event) => setOrgName(event.target.value)}
            className="max-w-xs"
          />
          <Input
            placeholder="slug-name"
            value={orgSlug}
            onChange={(event) => setOrgSlug(event.target.value)}
            className="max-w-xs"
          />
          <Button onClick={() => createOrg.mutate()} disabled={!orgName || !orgSlug}>
            Create
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Invite Member</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <div className="flex flex-wrap gap-2">
            <Input
              type="email"
              placeholder="teammate@example.com"
              value={inviteEmail}
              onChange={(event) => setInviteEmail(event.target.value)}
              className="max-w-xs"
            />
            <select
              value={inviteRole}
              onChange={(event) =>
                setInviteRole(
                  event.target.value === "admin"
                    ? "admin"
                    : event.target.value === "guest"
                      ? "guest"
                      : "member",
                )
              }
              className="h-9 rounded-md border border-border bg-background px-2 text-sm"
            >
              <option value="admin">admin</option>
              <option value="member">member</option>
              <option value="guest">guest</option>
            </select>
            <Button onClick={() => invite.mutate()} disabled={!activeOrgId || !inviteEmail}>
              Invite
            </Button>
          </div>
          {inviteResult && (
            <p className="font-mono text-xs text-muted-foreground">{inviteResult}</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Members</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {(membersQuery.data ?? []).map((member) => (
            <div
              key={member.id}
              className="flex items-center justify-between rounded border border-border p-3 text-sm"
            >
              <div>
                <div className="font-medium">{member.full_name}</div>
                <div className="text-xs text-muted-foreground">{member.email}</div>
              </div>
              <div className="flex items-center gap-2">
                <Badge>{member.role}</Badge>
                {member.role !== "owner" && (
                  <select
                    aria-label={`Change role for ${member.email}`}
                    value={member.role}
                    onChange={(event) =>
                      changeRole.mutate({ userId: member.user_id, role: event.target.value })
                    }
                    className="h-8 rounded border border-border bg-background px-2 text-xs"
                  >
                    <option value="admin">admin</option>
                    <option value="member">member</option>
                    <option value="guest">guest</option>
                  </select>
                )}
              </div>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

export default function OrgsPage(): React.JSX.Element {
  return (
    <AppShell>
      <OrgsContent />
    </AppShell>
  );
}
