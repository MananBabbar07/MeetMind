import {
  encodeAudioFrame,
  LIVE_PROTOCOL_VERSION,
  type LiveChannelTag,
  type ServerLiveMessage,
} from "./protocol";

export interface LiveClientOptions {
  wsUrl: string;
  meetingId: string;
  consentNoticeVersion: string;
  getToken: () => string | null;
  onMessage: (msg: ServerLiveMessage) => void;
  onStateChange?: (state: "connecting" | "recording" | "reconnecting" | "closed") => void;
  webSocketFactory?: (url: string) => WebSocket;
  maxReconnectAttempts?: number;
  baseBackoffMs?: number;
}

export class LiveMeetingClient {
  private ws: WebSocket | null = null;
  private seq = 0;
  private stoppedByUser = false;
  private reconnectAttempts = 0;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private ackTimer: ReturnType<typeof setInterval> | null = null;

  constructor(private readonly opts: LiveClientOptions) {}

  get lastSeq(): number {
    return this.seq;
  }

  connect(): void {
    this.stoppedByUser = false;
    this.openSocket();
  }

  private openSocket(): void {
    const token = this.opts.getToken();
    if (!token) {
      this.opts.onMessage({
        type: "error",
        protocol_version: LIVE_PROTOCOL_VERSION,
        code: "AUTH_REQUIRED",
        message: "Missing access token",
      });
      return;
    }
    this.opts.onStateChange?.(this.reconnectAttempts > 0 ? "reconnecting" : "connecting");
    const factory = this.opts.webSocketFactory ?? ((url: string) => new WebSocket(url));
    const socket = factory(this.opts.wsUrl);
    socket.binaryType = "arraybuffer";
    this.ws = socket;

    socket.onopen = () => {
      socket.send(
        JSON.stringify({
          type: "auth",
          protocol_version: LIVE_PROTOCOL_VERSION,
          token,
        }),
      );
      socket.send(
        JSON.stringify({
          type: "start",
          protocol_version: LIVE_PROTOCOL_VERSION,
          meeting_id: this.opts.meetingId,
          consent_notice_version: this.opts.consentNoticeVersion,
          last_seq: this.seq,
        }),
      );
      this.reconnectAttempts = 0;
      this.opts.onStateChange?.("recording");
      this.startAckLoop();
    };

    socket.onmessage = (event: MessageEvent<unknown>) => {
      if (typeof event.data !== "string") {
        return;
      }
      try {
        const parsed = JSON.parse(event.data) as ServerLiveMessage;
        this.opts.onMessage(parsed);
      } catch {
        this.opts.onMessage({
          type: "error",
          protocol_version: LIVE_PROTOCOL_VERSION,
          code: "INVALID_SERVER_MESSAGE",
          message: "Failed to parse server message",
        });
      }
    };

    socket.onclose = () => {
      this.stopAckLoop();
      if (this.stoppedByUser) {
        this.opts.onStateChange?.("closed");
        return;
      }
      const maxAttempts = this.opts.maxReconnectAttempts ?? 5;
      if (this.reconnectAttempts >= maxAttempts) {
        this.opts.onStateChange?.("closed");
        return;
      }
      this.reconnectAttempts += 1;
      const delay = (this.opts.baseBackoffMs ?? 500) * 2 ** (this.reconnectAttempts - 1);
      this.opts.onStateChange?.("reconnecting");
      this.reconnectTimer = setTimeout(() => this.openSocket(), delay);
    };
  }

  sendAudio(channel: LiveChannelTag, pcm16: Int16Array): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return;
    }
    this.seq += 1;
    this.ws.send(encodeAudioFrame(this.seq, channel, pcm16));
  }

  sendQuestion(text: string): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN || !text.trim()) {
      return;
    }
    this.ws.send(
      JSON.stringify({
        type: "question",
        protocol_version: LIVE_PROTOCOL_VERSION,
        text: text.trim(),
      }),
    );
  }

  refreshToken(newToken: string): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return;
    }
    this.ws.send(
      JSON.stringify({
        type: "refresh",
        protocol_version: LIVE_PROTOCOL_VERSION,
        token: newToken,
      }),
    );
  }

  stop(): void {
    this.stoppedByUser = true;
    this.stopAckLoop();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(
        JSON.stringify({
          type: "stop",
          protocol_version: LIVE_PROTOCOL_VERSION,
        }),
      );
    }
  }

  close(): void {
    this.stoppedByUser = true;
    this.stopAckLoop();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
  }

  private startAckLoop(): void {
    this.stopAckLoop();
    this.ackTimer = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN && this.seq > 0) {
        this.ws.send(
          JSON.stringify({
            type: "ack",
            protocol_version: LIVE_PROTOCOL_VERSION,
            last_seq: this.seq,
          }),
        );
      }
    }, 3000);
  }

  private stopAckLoop(): void {
    if (this.ackTimer) {
      clearInterval(this.ackTimer);
      this.ackTimer = null;
    }
  }
}
