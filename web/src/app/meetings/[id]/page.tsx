"use client";

import * as React from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, CheckCheck, Edit3, History, Trash2, X } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";
import { formatTimestamp, isActiveMeetingStatus } from "@/lib/format";
import type {
  ItemRevision,
  MeetingItem,
  MeetingItemsDetail,
  MeetingStatusDetail,
  MeetingSummaryDetail,
  TranscriptDetail,
  VerifiedItem,
} from "@/lib/types";

function MeetingDetailContent(): React.JSX.Element {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { activeOrgId, memberships } = useAuth();
  const meetingId = params.id;
  const jumpMsParam = searchParams.get("t");
  const jumpMs = jumpMsParam ? Number(jumpMsParam) : null;

  const [tab, setTab] = React.useState<"transcript" | "items" | "summary">(
    jumpMs !== null ? "transcript" : "items",
  );
  const [editing, setEditing] = React.useState<VerifiedItem | null>(null);
  const [editText, setEditText] = React.useState("");
  const [historyItem, setHistoryItem] = React.useState<VerifiedItem | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const activeRole = memberships.find((m) => m.org_id === activeOrgId)?.role;
  const canAdminDelete = activeRole === "owner" || activeRole === "admin";

  const meetingQuery = useQuery({
    queryKey: ["meeting", activeOrgId, meetingId],
    enabled: Boolean(activeOrgId && meetingId),
    queryFn: () => apiFetch<MeetingItem>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}`),
  });

  const statusQuery = useQuery({
    queryKey: ["meeting-status", activeOrgId, meetingId],
    enabled: Boolean(activeOrgId && meetingId),
    queryFn: () =>
      apiFetch<MeetingStatusDetail>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/status`),
    refetchInterval: (query) => {
      const current = query.state.data?.status;
      return current && isActiveMeetingStatus(current) ? 2000 : false;
    },
  });

  const transcriptQuery = useQuery({
    queryKey: ["transcript", activeOrgId, meetingId],
    enabled: Boolean(activeOrgId && meetingId),
    queryFn: () =>
      apiFetch<TranscriptDetail>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/transcript`),
    retry: false,
  });

  const itemsQuery = useQuery({
    queryKey: ["items", activeOrgId, meetingId],
    enabled: Boolean(activeOrgId && meetingId),
    queryFn: () =>
      apiFetch<MeetingItemsDetail>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items`),
  });

  const summaryQuery = useQuery({
    queryKey: ["summary", activeOrgId, meetingId],
    enabled: Boolean(activeOrgId && meetingId),
    queryFn: () =>
      apiFetch<MeetingSummaryDetail>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/summary`),
  });

  const revisionsQuery = useQuery({
    queryKey: ["revisions", activeOrgId, meetingId, historyItem?.id],
    enabled: Boolean(activeOrgId && meetingId && historyItem),
    queryFn: () =>
      apiFetch<ItemRevision[]>(
        `/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items/${historyItem?.item_type}/${historyItem?.id}/revisions`,
      ),
  });

  const invalidateAll = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["meeting", activeOrgId, meetingId] }),
      queryClient.invalidateQueries({ queryKey: ["meeting-status", activeOrgId, meetingId] }),
      queryClient.invalidateQueries({ queryKey: ["items", activeOrgId, meetingId] }),
      queryClient.invalidateQueries({ queryKey: ["summary", activeOrgId, meetingId] }),
    ]);
  };

  const actionMutation = useMutation({
    mutationFn: async (fn: () => Promise<unknown>) => fn(),
    onSuccess: async () => {
      setError(null);
      setEditing(null);
      await invalidateAll();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Action failed"),
  });

  const deleteMutation = useMutation({
    mutationFn: () =>
      apiFetch<void>(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["meetings", activeOrgId] });
      router.replace("/meetings");
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Delete failed"),
  });

  const allItems: VerifiedItem[] = [
    ...(itemsQuery.data?.action_items ?? []),
    ...(itemsQuery.data?.decisions ?? []),
    ...(itemsQuery.data?.open_questions ?? []),
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold">{meetingQuery.data?.title ?? "Meeting"}</h1>
            {statusQuery.data && <Badge>{statusQuery.data.status}</Badge>}
          </div>
          {statusQuery.data && (
            <p className="text-xs text-muted-foreground">
              LLM calls: {statusQuery.data.llm_usage.total_calls} · Cost: $
              {statusQuery.data.llm_usage.total_cost_usd.toFixed(4)}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              actionMutation.mutate(() =>
                apiFetch(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items/bulk-approve`, {
                  method: "POST",
                  body: JSON.stringify({}),
                }),
              )
            }
          >
            <CheckCheck className="mr-1 h-4 w-4" />
            Bulk Approve
          </Button>
          {statusQuery.data?.status === "awaiting_approval" && (
            <Button
              size="sm"
              onClick={() =>
                actionMutation.mutate(() =>
                  apiFetch(`/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/finalize`, {
                    method: "POST",
                  }),
                )
              }
            >
              Finalize & Embed
            </Button>
          )}
          {canAdminDelete && (
            <Button
              variant="destructive"
              size="sm"
              onClick={() => deleteMutation.mutate()}
              disabled={deleteMutation.isPending}
            >
              <Trash2 className="mr-1 h-4 w-4" />
              Delete Meeting
            </Button>
          )}
        </div>
      </div>

      {error && (
        <p role="alert" className="text-xs text-red-600 dark:text-red-400">
          {error}
        </p>
      )}

      <div className="flex gap-2 border-b border-border pb-2">
        {(["items", "transcript", "summary"] as const).map((t) => (
          <Button
            key={t}
            variant={tab === t ? "default" : "ghost"}
            size="sm"
            onClick={() => setTab(t)}
          >
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </Button>
        ))}
      </div>

      {tab === "transcript" && (
        <Card>
          <CardHeader>
            <CardTitle>
              Transcript
              {transcriptQuery.data
                ? ` (${transcriptQuery.data.diarization_status}, ${transcriptQuery.data.speaker_count} speakers)`
                : ""}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {transcriptQuery.data?.segments.map((seg) => {
              const highlighted = jumpMs !== null && jumpMs >= seg.start_ms && jumpMs <= seg.end_ms;
              return (
                <div
                  key={seg.id}
                  id={`seg-${seg.start_ms}`}
                  className={`rounded-md border p-3 text-sm ${
                    highlighted
                      ? "border-primary bg-primary/10"
                      : seg.is_quarantined
                        ? "border-red-500/40 bg-red-500/10"
                        : "border-border"
                  }`}
                >
                  <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
                    <Badge variant="secondary">{seg.speaker_label}</Badge>
                    <span className="font-mono text-muted-foreground">
                      {formatTimestamp(seg.start_ms)} - {formatTimestamp(seg.end_ms)}
                    </span>
                    {seg.sentiment_label && (
                      <Badge variant="secondary">{seg.sentiment_label}</Badge>
                    )}
                    {seg.is_quarantined && (
                      <Badge variant="danger">
                        <AlertTriangle className="mr-1 h-3 w-3" />
                        Quarantined: {seg.quarantine_reason ?? "injection flagged"}
                      </Badge>
                    )}
                  </div>
                  <p>{seg.text}</p>
                </div>
              );
            })}
            {!transcriptQuery.data && (
              <p className="text-sm text-muted-foreground">Transcript not available yet.</p>
            )}
          </CardContent>
        </Card>
      )}

      {tab === "summary" && (
        <Card>
          <CardHeader>
            <CardTitle>Summary & Sentiment</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p>{summaryQuery.data?.summary ?? "No summary generated yet."}</p>
            {summaryQuery.data?.overall_sentiment && (
              <div className="flex items-center gap-2">
                <Badge>{summaryQuery.data.overall_sentiment}</Badge>
                <span className="text-xs text-muted-foreground">
                  score: {summaryQuery.data.overall_sentiment_score?.toFixed(2)}
                </span>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {tab === "items" && (
        <div className="space-y-3">
          {allItems.length === 0 ? (
            <Card>
              <CardContent className="p-6 text-sm text-muted-foreground">
                No extracted items yet.
              </CardContent>
            </Card>
          ) : (
            allItems.map((item) => (
              <Card key={item.id}>
                <CardContent className="space-y-2 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="secondary">{item.item_type}</Badge>
                      <Badge
                        variant={
                          item.status === "approved"
                            ? "success"
                            : item.status === "rejected"
                              ? "danger"
                              : "warning"
                        }
                      >
                        {item.status}
                      </Badge>
                      {item.review_verdict && (
                        <Badge variant="secondary">review: {item.review_verdict}</Badge>
                      )}
                      {item.judge_score !== null && (
                        <Badge variant={item.needs_review ? "warning" : "success"}>
                          judge: {item.judge_score.toFixed(2)}
                        </Badge>
                      )}
                      <span className="font-mono text-xs text-muted-foreground">
                        {formatTimestamp(item.timestamp_start_ms)}
                      </span>
                      <span className="text-xs text-muted-foreground">rev {item.revision}</span>
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {!item.is_finalized && (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              actionMutation.mutate(() =>
                                apiFetch(
                                  `/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items/${item.item_type}/${item.id}/approve`,
                                  { method: "POST" },
                                ),
                              )
                            }
                          >
                            <Check className="mr-1 h-3 w-3" />
                            Approve
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              actionMutation.mutate(() =>
                                apiFetch(
                                  `/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items/${item.item_type}/${item.id}/reject`,
                                  {
                                    method: "POST",
                                    body: JSON.stringify({ reason: "Rejected during review" }),
                                  },
                                ),
                              )
                            }
                          >
                            <X className="mr-1 h-3 w-3" />
                            Reject
                          </Button>
                        </>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          setEditing(item);
                          setEditText(item.text);
                        }}
                      >
                        <Edit3 className="h-3 w-3" />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setHistoryItem(item)}>
                        <History className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                  {editing?.id === item.id ? (
                    <div className="flex gap-2">
                      <Input
                        value={editText}
                        onChange={(event) => setEditText(event.target.value)}
                      />
                      <Button
                        size="sm"
                        onClick={() =>
                          actionMutation.mutate(() =>
                            apiFetch(
                              `/api/v1/orgs/${activeOrgId}/meetings/${meetingId}/items/${item.item_type}/${item.id}`,
                              {
                                method: "PATCH",
                                body: JSON.stringify({ text: editText, reason: "UI edit" }),
                              },
                            ),
                          )
                        }
                      >
                        Save
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <p className="text-sm font-medium">{item.text}</p>
                  )}
                  <p className="text-xs text-muted-foreground">
                    Quote: &ldquo;{item.source_quote}&rdquo;
                  </p>
                  {item.judge_rationale && (
                    <p className="text-xs text-muted-foreground">Judge: {item.judge_rationale}</p>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      )}

      {historyItem && (
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Revision History (rev {historyItem.revision})</CardTitle>
            <Button variant="ghost" size="sm" onClick={() => setHistoryItem(null)}>
              Close
            </Button>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(revisionsQuery.data ?? []).length === 0 ? (
              <p className="text-muted-foreground">No revisions recorded yet.</p>
            ) : (
              (revisionsQuery.data ?? []).map((rev) => (
                <div key={rev.id} className="rounded border border-border p-2">
                  <div className="font-medium">Revision {rev.revision}</div>
                  <div>Reason: {rev.reason ?? "—"}</div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default function MeetingDetailPage(): React.JSX.Element {
  return (
    <AppShell>
      <MeetingDetailContent />
    </AppShell>
  );
}
