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
import { formatBytes } from "@/lib/format";
import type { AuditLogEntry, KappaStats, OrgPolicy, OrgUsage } from "@/lib/types";

function AdminContent(): React.JSX.Element {
  const { activeOrgId } = useAuth();
  const queryClient = useQueryClient();
  const [actionFilter, setActionFilter] = React.useState("");
  const [audioRetention, setAudioRetention] = React.useState("30");
  const [judgeThreshold, setJudgeThreshold] = React.useState("0.7");
  const [piiMode, setPiiMode] = React.useState<"redact" | "mask" | "off">("redact");
  const [notice, setNotice] = React.useState<string | null>(null);

  const policyQuery = useQuery({
    queryKey: ["policy", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<OrgPolicy>(`/api/v1/orgs/${activeOrgId}/policy`),
  });

  React.useEffect(() => {
    if (policyQuery.data) {
      setAudioRetention(String(policyQuery.data.audio_retention_days));
      setJudgeThreshold(String(policyQuery.data.judge_threshold));
      setPiiMode(policyQuery.data.pii_mode);
    }
  }, [policyQuery.data]);

  const usageQuery = useQuery({
    queryKey: ["usage", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<OrgUsage>(`/api/v1/orgs/${activeOrgId}/usage`),
  });

  const kappaQuery = useQuery({
    queryKey: ["kappa", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<KappaStats>(`/api/v1/orgs/${activeOrgId}/metrics/kappa`),
  });

  const auditQuery = useQuery({
    queryKey: ["audit", activeOrgId, actionFilter],
    enabled: Boolean(activeOrgId),
    queryFn: () => {
      const qs = actionFilter ? `?action=${encodeURIComponent(actionFilter)}` : "";
      return apiFetch<{ items: AuditLogEntry[] }>(`/api/v1/orgs/${activeOrgId}/audit-logs${qs}`);
    },
  });

  const savePolicy = useMutation({
    mutationFn: () =>
      apiFetch<OrgPolicy>(`/api/v1/orgs/${activeOrgId}/policy`, {
        method: "PATCH",
        body: JSON.stringify({
          audio_retention_days: Number(audioRetention),
          judge_threshold: Number(judgeThreshold),
          pii_mode: piiMode,
        }),
      }),
    onSuccess: async () => {
      setNotice("Policy updated");
      await queryClient.invalidateQueries({ queryKey: ["policy", activeOrgId] });
    },
  });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Admin Dashboard</h1>
      {notice && <p className="text-xs text-emerald-600 dark:text-emerald-400">{notice}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Quotas & Usage</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {usageQuery.data ? (
              <>
                <div>
                  Minutes: {usageQuery.data.meeting_minutes_used} /{" "}
                  {usageQuery.data.meeting_minutes_limit}
                </div>
                <div>
                  Storage: {formatBytes(usageQuery.data.storage_bytes_used)} /{" "}
                  {formatBytes(usageQuery.data.storage_bytes_limit)}
                </div>
                <div>
                  Requests today: {usageQuery.data.requests_used_today} /{" "}
                  {usageQuery.data.requests_limit}
                </div>
                <div>
                  Voice seconds: {usageQuery.data.voice_seconds_used} /{" "}
                  {usageQuery.data.voice_seconds_limit}
                </div>
              </>
            ) : (
              <p className="text-muted-foreground">Unavailable</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Judge Agreement (Cohen&apos;s Kappa)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {kappaQuery.data ? (
              <>
                <div>
                  Kappa: {kappaQuery.data.kappa !== null ? kappaQuery.data.kappa : "N/A"} (
                  {kappaQuery.data.sample_size} labels)
                </div>
                {kappaQuery.data.reason && (
                  <p className="text-xs text-muted-foreground">{kappaQuery.data.reason}</p>
                )}
              </>
            ) : (
              <p className="text-muted-foreground">Unavailable</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Policies (Retention, PII, Judge)</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-4">
          <div className="space-y-1">
            <label htmlFor="audio-retention" className="text-xs font-medium">
              Audio retention days
            </label>
            <Input
              id="audio-retention"
              type="number"
              min={0}
              value={audioRetention}
              onChange={(event) => setAudioRetention(event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="judge-threshold" className="text-xs font-medium">
              Judge threshold
            </label>
            <Input
              id="judge-threshold"
              type="number"
              step="0.05"
              min={0}
              max={1}
              value={judgeThreshold}
              onChange={(event) => setJudgeThreshold(event.target.value)}
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="pii-mode" className="text-xs font-medium">
              PII mode
            </label>
            <select
              id="pii-mode"
              value={piiMode}
              onChange={(event) =>
                setPiiMode(
                  event.target.value === "mask"
                    ? "mask"
                    : event.target.value === "off"
                      ? "off"
                      : "redact",
                )
              }
              className="h-9 w-full rounded-md border border-border bg-background px-2 text-sm"
            >
              <option value="redact">redact</option>
              <option value="mask">mask</option>
              <option value="off">off</option>
            </select>
          </div>
          <div className="flex items-end">
            <Button onClick={() => savePolicy.mutate()} disabled={savePolicy.isPending}>
              Save Policy
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2">
          <CardTitle>Audit Log</CardTitle>
          <Input
            placeholder="Filter by action (e.g. qa.asked)"
            value={actionFilter}
            onChange={(event) => setActionFilter(event.target.value)}
            className="max-w-xs"
          />
        </CardHeader>
        <CardContent className="space-y-2 text-xs">
          {(auditQuery.data?.items ?? []).map((entry) => (
            <div
              key={entry.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-border p-2"
            >
              <div className="flex items-center gap-2">
                <Badge variant="secondary">{entry.action}</Badge>
                <span>{entry.resource_type}</span>
              </div>
              <span className="text-muted-foreground">
                {new Date(entry.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}

export default function AdminPage(): React.JSX.Element {
  return (
    <AppShell>
      <AdminContent />
    </AppShell>
  );
}
