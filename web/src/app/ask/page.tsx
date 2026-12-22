"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mic, Send, Square } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";
import { formatTimestamp } from "@/lib/format";
import type { QAMessage, QASessionDetail, QASessionSummary } from "@/lib/types";

function AskContent(): React.JSX.Element {
  const { activeOrgId } = useAuth();
  const queryClient = useQueryClient();
  const [question, setQuestion] = React.useState("");
  const [delivery, setDelivery] = React.useState<"text" | "speech">("text");
  const [sessionId, setSessionId] = React.useState<string | null>(null);
  const [latestMessage, setLatestMessage] = React.useState<QAMessage | null>(null);
  const [recording, setRecording] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const recorderRef = React.useRef<MediaRecorder | null>(null);
  const chunksRef = React.useRef<Blob[]>([]);

  const sessionsQuery = useQuery({
    queryKey: ["qa-sessions", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: () => apiFetch<QASessionSummary[]>(`/api/v1/orgs/${activeOrgId}/qa/sessions`),
  });

  const detailQuery = useQuery({
    queryKey: ["qa-session", activeOrgId, sessionId],
    enabled: Boolean(activeOrgId && sessionId),
    queryFn: () =>
      apiFetch<QASessionDetail>(`/api/v1/orgs/${activeOrgId}/qa/sessions/${sessionId}`),
  });

  const askTextMutation = useMutation({
    mutationFn: () =>
      apiFetch<QAMessage>(`/api/v1/orgs/${activeOrgId}/qa/ask`, {
        method: "POST",
        body: JSON.stringify({
          question,
          session_id: sessionId,
          delivery,
        }),
      }),
    onSuccess: async (msg) => {
      setQuestion("");
      setError(null);
      setSessionId(msg.session_id);
      setLatestMessage(msg);
      await queryClient.invalidateQueries({ queryKey: ["qa-sessions", activeOrgId] });
      await queryClient.invalidateQueries({
        queryKey: ["qa-session", activeOrgId, msg.session_id],
      });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to ask question"),
  });

  const askVoiceMutation = useMutation({
    mutationFn: async (audioBlob: Blob) => {
      const formData = new FormData();
      formData.append("file", audioBlob, "question.webm");
      formData.append("delivery", delivery);
      if (sessionId) {
        formData.append("session_id", sessionId);
      }
      return apiFetch<QAMessage>(`/api/v1/orgs/${activeOrgId}/qa/ask/voice`, {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: async (msg) => {
      setError(null);
      setSessionId(msg.session_id);
      setLatestMessage(msg);
      await queryClient.invalidateQueries({ queryKey: ["qa-sessions", activeOrgId] });
      await queryClient.invalidateQueries({
        queryKey: ["qa-session", activeOrgId, msg.session_id],
      });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Voice query failed"),
  });

  async function toggleRecording(): Promise<void> {
    if (recording && recorderRef.current) {
      recorderRef.current.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        askVoiceMutation.mutate(blob);
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Microphone unavailable");
    }
  }

  const messages = detailQuery.data?.messages ?? (latestMessage ? [latestMessage] : []);

  return (
    <div className="grid gap-6 md:grid-cols-[260px_1fr]">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>History</CardTitle>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setSessionId(null);
              setLatestMessage(null);
            }}
          >
            New
          </Button>
        </CardHeader>
        <CardContent className="space-y-1">
          {(sessionsQuery.data ?? []).map((sess) => (
            <button
              key={sess.id}
              type="button"
              onClick={() => setSessionId(sess.id)}
              className={`w-full truncate rounded px-2 py-1.5 text-left text-xs ${
                sess.id === sessionId ? "bg-muted font-medium" : "hover:bg-muted"
              }`}
            >
              {sess.title ?? "Untitled session"}
            </button>
          ))}
        </CardContent>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Ask Your Meetings</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Input
                aria-label="Question"
                placeholder="What did we decide about the launch?"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                className="flex-1"
              />
              <select
                aria-label="Answer delivery"
                value={delivery}
                onChange={(event) =>
                  setDelivery(event.target.value === "speech" ? "speech" : "text")
                }
                className="h-9 rounded-md border border-border bg-background px-2 text-xs"
              >
                <option value="text">Text only</option>
                <option value="speech">Text + Speech</option>
              </select>
              <Button
                type="button"
                disabled={!question.trim() || askTextMutation.isPending}
                onClick={() => askTextMutation.mutate()}
              >
                <Send className="mr-1 h-4 w-4" />
                Ask
              </Button>
              <Button
                type="button"
                variant={recording ? "destructive" : "outline"}
                aria-label={recording ? "Stop recording" : "Record voice question"}
                onClick={() => void toggleRecording()}
              >
                {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </Button>
            </div>
            {error && (
              <p role="alert" className="text-xs text-red-600 dark:text-red-400">
                {error}
              </p>
            )}
          </CardContent>
        </Card>

        <div className="space-y-3">
          {messages.map((msg) => (
            <Card key={msg.id}>
              <CardContent className="space-y-3 p-4">
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Badge variant="secondary">{msg.question_source}</Badge>
                  <span>{msg.question}</span>
                </div>
                <p className="text-sm">{msg.answer}</p>
                {msg.citations.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {msg.citations.map((cit) => (
                      <Link
                        key={`${msg.id}-${cit.chunk_id}`}
                        href={`/meetings/${cit.meeting_id}?t=${cit.start_ms}`}
                      >
                        <Badge variant="default">
                          {cit.speaker ?? "Speaker"} @ {formatTimestamp(cit.start_ms)}
                        </Badge>
                      </Link>
                    ))}
                  </div>
                )}
                {msg.tts_audio_url && (
                  <audio controls src={`/api/backend${msg.tts_audio_url}`} className="w-full" />
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function AskPage(): React.JSX.Element {
  return (
    <AppShell>
      <AskContent />
    </AppShell>
  );
}
