import { describe, expect, it, vi } from "vitest";
import { LiveMeetingClient } from "@/lib/live-client/client";
import {
  CHANNEL_MIC,
  decodeAudioHeader,
  encodeAudioFrame,
  type ServerLiveMessage,
} from "@/lib/live-client/protocol";

class FakeSocket {
  static OPEN = 1;
  readyState = FakeSocket.OPEN;
  binaryType = "arraybuffer";
  sent: Array<string | ArrayBuffer> = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent<unknown>) => void) | null = null;
  onclose: (() => void) | null = null;

  send(data: string | ArrayBuffer): void {
    this.sent.push(data);
  }

  close(): void {
    this.readyState = 3;
    this.onclose?.();
  }
}

describe("live-client protocol and reconnect", () => {
  it("encodes and decodes binary audio frame headers", () => {
    const pcm = new Int16Array([100, -100, 200]);
    const frame = encodeAudioFrame(42, CHANNEL_MIC, pcm);
    const header = decodeAudioHeader(frame);
    expect(header.seq).toBe(42);
    expect(header.channel).toBe(CHANNEL_MIC);
    expect(frame.byteLength).toBe(5 + pcm.byteLength);
  });

  it("authenticates, streams audio, sends questions, and resumes with last_seq", () => {
    vi.useFakeTimers();
    const sockets: FakeSocket[] = [];
    const received: ServerLiveMessage[] = [];
    const client = new LiveMeetingClient({
      wsUrl: "ws://localhost:8000/api/v1/live/ws",
      meetingId: "m-1",
      consentNoticeVersion: "2026-01",
      getToken: () => "jwt-token",
      onMessage: (m) => received.push(m),
      baseBackoffMs: 100,
      webSocketFactory: () => {
        const s = new FakeSocket();
        sockets.push(s);
        return s as unknown as WebSocket;
      },
    });

    client.connect();
    const s1 = sockets[0];
    expect(s1).toBeDefined();
    s1?.onopen?.();
    expect(JSON.parse(String(s1?.sent[0]))).toMatchObject({ type: "auth", token: "jwt-token" });
    expect(JSON.parse(String(s1?.sent[1]))).toMatchObject({ type: "start", last_seq: 0 });

    client.sendAudio(CHANNEL_MIC, new Int16Array([1, 2, 3, 4]));
    expect(client.lastSeq).toBe(1);
    client.sendQuestion("What was decided?");
    expect(JSON.parse(String(s1?.sent[3]))).toMatchObject({
      type: "question",
      text: "What was decided?",
    });

    s1?.onclose?.();
    vi.advanceTimersByTime(150);
    const s2 = sockets[1];
    expect(s2).toBeDefined();
    s2?.onopen?.();
    expect(JSON.parse(String(s2?.sent[1]))).toMatchObject({ type: "start", last_seq: 1 });

    client.stop();
    expect(JSON.parse(String(s2?.sent[2]))).toMatchObject({ type: "stop" });
    vi.useRealTimers();
    expect(received.length).toBe(0);
  });
});
