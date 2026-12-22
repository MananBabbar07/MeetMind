"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, Monitor, Radio, Send, Square } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { useAuth } from "@/components/auth-provider";
import { RecordingConsentNotice } from "@/components/recording-consent-notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { apiFetch } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth-memory";
import { formatTimestamp } from "@/lib/format";
import { LiveMeetingClient } from "@/lib/live-client/client";
import {
  CHANNEL_MIC,
  CHANNEL_TAB,
  type LiveChannelTag,
  type LiveCitation,
  type ServerLiveMessage,
} from "@/lib/live-client/protocol";
import type { MeetingItem } from "@/lib/types";

interface LiveCaption {
  key: string;
  speaker: string;
  channel: "mic" | "tab";
  start_ms: number;
  end_ms: number;
  text: string;
  isFinal: boolean;
}

interface LiveCandidate {
  candidate_id: string;
  item_type: "action_item" | "decision" | "open_question";
  text: string;
  judge_score: number;
  timestamp_start_ms: number;
  timestamp_end_ms: number;
  decision_detected: boolean;
}

interface LiveQA {
  question: string;
  answer: string;
  citations: LiveCitation[];
}

function defaultWsUrl(): string {
  const configured = process.env.NEXT_PUBLIC_WS_URL;
  if (configured) {
    return configured;
  }
  if (typeof window === "undefined") {
    return "ws://localhost:8000/api/v1/live/ws";
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.hostname}:8000/api/v1/live/ws`;
}

function LiveContent(): React.JSX.Element {
  const { activeOrgId } = useAuth();
  const router = useRouter();
  const [title, setTitle] = React.useState("Live Meeting");
  const [consent, setConsent] = React.useState(false);
  const [meetingId, setMeetingId] = React.useState<string | null>(null);
  const [status, setStatus] = React.useState<string>("idle");
  const [degraded, setDegraded] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [captions, setCaptions] = React.useState<LiveCaption[]>([]);
  const [candidates, setCandidates] = React.useState<LiveCandidate[]>([]);
  const [question, setQuestion] = React.useState("");
  const [qaList, setQaList] = React.useState<LiveQA[]>([]);

  const clientRef = React.useRef<LiveMeetingClient | null>(null);
  const audioCtxRef = React.useRef<AudioContext | null>(null);
  const streamsRef = React.useRef<MediaStream[]>([]);

  const stopMedia = React.useCallback(() => {
    for (const stream of streamsRef.current) {
      stream.getTracks().forEach((track) => track.stop());
    }
    streamsRef.current = [];
    if (audioCtxRef.current) {
      void audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
  }, []);

  React.useEffect(() => {
    return () => {
      stopMedia();
      clientRef.current?.close();
    };
  }, [stopMedia]);

  function handleServerMessage(msg: ServerLiveMessage): void {
    if (msg.type === "status") {
      setStatus(msg.state);
      if (msg.state === "handoff_enqueued" && msg.meeting_id) {
        stopMedia();
        router.push(`/meetings/${msg.meeting_id}`);
      }
      return;
    }
    if (msg.type === "session_resumed") {
      setStatus("recording");
      return;
    }
    if (msg.type === "caption_partial") {
      setCaptions((prev) => [
        ...prev.filter((c) => c.isFinal),
        {
          key: "partial",
          speaker: msg.speaker,
          channel: msg.channel,
          start_ms: msg.start_ms,
          end_ms: msg.end_ms,
          text: msg.text,
          isFinal: false,
        },
      ]);
      return;
    }
    if (msg.type === "caption_final") {
      setCaptions((prev) => [
        ...prev.filter((c) => c.isFinal),
        {
          key: `final-${msg.sequence_num}`,
          speaker: msg.speaker,
          channel: msg.channel,
          start_ms: msg.start_ms,
          end_ms: msg.end_ms,
          text: msg.text,
          isFinal: true,
        },
      ]);
      return;
    }
    if (msg.type === "item_candidate") {
      setCandidates((prev) =>
        prev.some((c) => c.candidate_id === msg.candidate_id)
          ? prev
          : [
              ...prev,
              {
                candidate_id: msg.candidate_id,
                item_type: msg.item_type,
                text: msg.text,
                judge_score: msg.judge_score,
                timestamp_start_ms: msg.timestamp_start_ms,
                timestamp_end_ms: msg.timestamp_end_ms,
                decision_detected: msg.decision_detected,
              },
            ],
      );
      return;
    }
    if (msg.type === "qa_answer") {
      setQaList((prev) => [
        { question: msg.question, answer: msg.answer, citations: msg.citations },
        ...prev,
      ]);
      return;
    }
    if (msg.type === "degraded") {
      setDegraded(`High load (${msg.reason}): window widened to ${msg.window_seconds}s`);
      return;
    }
    if (msg.type === "error") {
      setError(`${msg.code}: ${msg.message}`);
    }
  }

  async function attachStream(
    ctx: AudioContext,
    stream: MediaStream,
    channel: LiveChannelTag,
    liveClient: LiveMeetingClient,
  ): Promise<void> {
    if (stream.getAudioTracks().length === 0) {
      return;
    }
    const source = ctx.createMediaStreamSource(stream);
    const worklet = new AudioWorkletNode(ctx, "pcm-resampler-processor");
    worklet.port.onmessage = (event: MessageEvent<Int16Array>) => {
      if (event.data instanceof Int16Array) {
        liveClient.sendAudio(channel, event.data);
      }
    };
    source.connect(worklet);
    worklet.connect(ctx.destination);
  }

  async function startLive(): Promise<void> {
    if (!activeOrgId) {
      setError("Select an organization first");
      return;
    }
    if (!consent) {
      setError("Recording consent must be acknowledged before starting");
      return;
    }
    setError(null);
    setDegraded(null);
    try {
      const created = await apiFetch<MeetingItem>(`/api/v1/orgs/${activeOrgId}/meetings`, {
        method: "POST",
        body: JSON.stringify({ title: title.trim() || "Live Meeting", consent_recorded: false }),
      });
      setMeetingId(created.id);

      const liveClient = new LiveMeetingClient({
        wsUrl: defaultWsUrl(),
        meetingId: created.id,
        consentNoticeVersion: "2026-01",
        getToken: () => getAccessToken(),
        onMessage: handleServerMessage,
        onStateChange: (s) => setStatus(s),
      });
      clientRef.current = liveClient;
      liveClient.connect();

      const ctx = new AudioContext();
      await ctx.audioWorklet.addModule("/pcm-worklet.js");
      audioCtxRef.current = ctx;

      try {
        const displayStream = await navigator.mediaDevices.getDisplayMedia({
          video: true,
          audio: true,
        });
        streamsRef.current.push(displayStream);
        await attachStream(ctx, displayStream, CHANNEL_TAB, liveClient);
      } catch {
        setError(
          "Tab audio capture cancelled or unavailable; continuing with microphone if granted",
        );
      }

      const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamsRef.current.push(micStream);
      await attachStream(ctx, micStream, CHANNEL_MIC, liveClient);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start live session");
      setStatus("idle");
    }
  }

  function stopLive(): void {
    setStatus("stopping");
    stopMedia();
    clientRef.current?.stop();
  }

  const isRecording =
    status === "recording" || status === "connecting" || status === "reconnecting";

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold">
            <Radio className={`h-5 w-5 ${isRecording ? "animate-pulse text-red-500" : ""}`} />
            Live Meeting
          </h1>
          <p className="text-sm text-muted-foreground">
            Live speaker labels are limited to <strong>You</strong> (mic) and{" "}
            <strong>Others</strong> (shared tab). Full diarization runs post-meeting.
          </p>
        </div>
        {isRecording && (
          <Badge variant="danger" className="gap-1.5">
            <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
            Recording Live ({status})
          </Badge>
        )}
      </div>

      {degraded && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-800 dark:text-amber-300"
        >
          <AlertTriangle className="h-4 w-4" />
          {degraded}
        </div>
      )}

      {error && (
        <p role="alert" className="text-xs text-red-600 dark:text-red-400">
          {error}
        </p>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Monitor className="h-4 w-4" />
            Session Controls
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            aria-label="Live meeting title"
            value={title}
            disabled={isRecording}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="Weekly Standup"
          />
          <RecordingConsentNotice
            acknowledged={consent}
            onAcknowledgeChange={setConsent}
            contextLabel="live capture"
          />
          <div className="flex flex-wrap gap-2">
            {!isRecording ? (
              <Button type="button" onClick={() => void startLive()} disabled={!activeOrgId}>
                <Radio className="mr-1 h-4 w-4" />
                Start Live Capture
              </Button>
            ) : (
              <Button type="button" variant="destructive" onClick={stopLive}>
                <Square className="mr-1 h-4 w-4" />
                Stop & Process
              </Button>
            )}
            {meetingId && (
              <span className="self-center text-xs text-muted-foreground">
                Meeting ID: {meetingId}
              </span>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Live Captions</CardTitle>
          </CardHeader>
          <CardContent className="max-h-96 space-y-2 overflow-y-auto">
            {captions.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Captions will appear once audio flows.
              </p>
            ) : (
              captions.map((cap) => (
                <div
                  key={cap.key}
                  className={`rounded border p-2 text-sm ${
                    cap.isFinal ? "border-border" : "border-dashed border-primary/50 opacity-80"
                  }`}
                >
                  <div className="mb-1 flex items-center gap-2 text-xs">
                    <Badge variant={cap.channel === "mic" ? "default" : "secondary"}>
                      {cap.speaker}
                    </Badge>
                    <span className="font-mono text-muted-foreground">
                      {formatTimestamp(cap.start_ms)}
                    </span>
                  </div>
                  <p>{cap.text}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Advisory Item Candidates</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {candidates.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  Candidates appear periodically and are advisory only until post-meeting review.
                </p>
              ) : (
                candidates.map((cand) => (
                  <div key={cand.candidate_id} className="rounded border border-border p-2 text-xs">
                    <div className="mb-1 flex flex-wrap gap-1">
                      <Badge variant="secondary">{cand.item_type}</Badge>
                      <Badge variant="default">score {cand.judge_score.toFixed(2)}</Badge>
                      {cand.decision_detected && <Badge variant="warning">Decision detected</Badge>}
                    </div>
                    <p>{cand.text}</p>
                    <span className="font-mono text-muted-foreground">
                      {formatTimestamp(cand.timestamp_start_ms)}
                    </span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Ask Past Meetings (Text Only)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <div className="flex gap-2">
                <Input
                  aria-label="Live question"
                  placeholder="Ask during the call..."
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                />
                <Button
                  type="button"
                  size="sm"
                  disabled={!isRecording || !question.trim()}
                  onClick={() => {
                    clientRef.current?.sendQuestion(question);
                    setQuestion("");
                  }}
                >
                  <Send className="h-4 w-4" />
                </Button>
              </div>
              {qaList.map((item, idx) => (
                <div key={idx} className="rounded border border-border p-2 text-xs">
                  <p className="font-medium">{item.question}</p>
                  <p className="text-muted-foreground">{item.answer}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function LivePage(): React.JSX.Element {
  return (
    <AppShell>
      <LiveContent />
    </AppShell>
  );
}
