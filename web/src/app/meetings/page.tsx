"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Upload } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { RecordingConsentNotice } from "@/components/recording-consent-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";
import { formatBytes, isActiveMeetingStatus } from "@/lib/format";
import type { MeetingItem } from "@/lib/types";

function statusVariant(status: string): "default" | "secondary" | "warning" | "success" | "danger" {
  if (status === "finalized") {
    return "success";
  }
  if (status === "awaiting_approval") {
    return "warning";
  }
  if (status === "failed") {
    return "danger";
  }
  if (isActiveMeetingStatus(status)) {
    return "default";
  }
  return "secondary";
}

function MeetingsContent(): React.JSX.Element {
  const { activeOrgId } = useAuth();
  const queryClient = useQueryClient();
  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [title, setTitle] = React.useState("");
  const [file, setFile] = React.useState<File | null>(null);
  const [consent, setConsent] = React.useState(false);
  const [uploadProgress, setUploadProgress] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const meetingsQuery = useQuery({
    queryKey: ["meetings", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<MeetingItem[]>(`/api/v1/orgs/${activeOrgId}/meetings`),
    refetchInterval: (query) => {
      const rows = query.state.data;
      if (rows && rows.some((row) => isActiveMeetingStatus(row.status))) {
        return 2000;
      }
      return false;
    },
  });

  const createAndUpload = useMutation({
    mutationFn: async () => {
      if (!activeOrgId) {
        throw new Error("Select or create an organization first");
      }
      if (!title.trim()) {
        throw new Error("Meeting title is required");
      }
      if (file && !consent) {
        throw new Error("Recording consent must be confirmed before uploading");
      }
      setUploadProgress("Creating meeting...");
      const created = await apiFetch<MeetingItem>(`/api/v1/orgs/${activeOrgId}/meetings`, {
        method: "POST",
        body: JSON.stringify({ title: title.trim(), consent_recorded: consent }),
      });
      if (file) {
        setUploadProgress("Uploading and processing audio...");
        const formData = new FormData();
        formData.append("file", file);
        await apiFetch(`/api/v1/orgs/${activeOrgId}/meetings/${created.id}/upload?sync=true`, {
          method: "POST",
          body: formData,
        });
      }
      return created;
    },
    onSuccess: async () => {
      setTitle("");
      setFile(null);
      setConsent(false);
      setUploadProgress(null);
      setError(null);
      await queryClient.invalidateQueries({ queryKey: ["meetings", activeOrgId] });
    },
    onError: (err) => {
      setUploadProgress(null);
      setError(err instanceof Error ? err.message : "Upload failed");
    },
  });

  const filtered = (meetingsQuery.data ?? []).filter((meeting) => {
    const matchText = meeting.title.toLowerCase().includes(search.toLowerCase());
    const matchStatus = statusFilter === "all" || meeting.status === statusFilter;
    return matchText && matchStatus;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-semibold">Meetings</h1>
          <p className="text-sm text-muted-foreground">
            Upload recordings, monitor pipeline progress, and review verified outputs.
          </p>
        </div>
        <Link href="/ask">
          <Button variant="outline">Ask across meetings</Button>
        </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Upload className="h-4 w-4" />
            New Meeting & Audio Upload
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Input
              aria-label="Meeting title"
              placeholder="Q2 Product Sync"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
            <Input
              aria-label="Audio file"
              type="file"
              accept=".wav,.mp3,.m4a,.ogg,.webm,.mp4"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </div>
          <RecordingConsentNotice
            acknowledged={consent}
            onAcknowledgeChange={setConsent}
            contextLabel="upload"
          />
          {uploadProgress && <p className="text-xs text-primary">{uploadProgress}</p>}
          {error && (
            <p role="alert" className="text-xs text-red-600 dark:text-red-400">
              {error}
            </p>
          )}
          <Button
            type="button"
            disabled={createAndUpload.isPending || !activeOrgId}
            onClick={() => createAndUpload.mutate()}
          >
            <Plus className="mr-1 h-4 w-4" />
            {createAndUpload.isPending ? "Working..." : file ? "Create & Upload" : "Create Meeting"}
          </Button>
        </CardContent>
      </Card>

      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          aria-label="Filter meetings"
          placeholder="Search meetings..."
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="sm:max-w-xs"
        />
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(event) => setStatusFilter(event.target.value)}
          className="h-9 rounded-md border border-border bg-background px-3 text-sm"
        >
          <option value="all">All statuses</option>
          <option value="created">created</option>
          <option value="uploaded">uploaded</option>
          <option value="transcribing">transcribing</option>
          <option value="diarizing">diarizing</option>
          <option value="analyzing">analyzing</option>
          <option value="reviewing">reviewing</option>
          <option value="awaiting_approval">awaiting_approval</option>
          <option value="finalized">finalized</option>
          <option value="failed">failed</option>
        </select>
      </div>

      <div className="grid gap-3">
        {filtered.length === 0 ? (
          <Card>
            <CardContent className="p-6 text-sm text-muted-foreground">
              No meetings match your filter.
            </CardContent>
          </Card>
        ) : (
          filtered.map((meeting) => (
            <Link key={meeting.id} href={`/meetings/${meeting.id}`}>
              <Card className="transition-colors hover:bg-muted/50">
                <CardContent className="flex flex-col justify-between gap-2 p-4 sm:flex-row sm:items-center">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-medium">{meeting.title}</span>
                      <Badge variant={statusVariant(meeting.status)}>{meeting.status}</Badge>
                      {meeting.audio_purged && <Badge variant="secondary">audio purged</Badge>}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Duration: {meeting.duration_seconds}s · Size:{" "}
                      {formatBytes(meeting.audio_size_bytes)}
                    </p>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {new Date(meeting.created_at).toLocaleString()}
                  </span>
                </CardContent>
              </Card>
            </Link>
          ))
        )}
      </div>
    </div>
  );
}

export default function MeetingsPage(): React.JSX.Element {
  return (
    <AppShell>
      <MeetingsContent />
    </AppShell>
  );
}
