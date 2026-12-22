export const LIVE_PROTOCOL_VERSION = "1";
export const CHANNEL_MIC = 0;
export const CHANNEL_TAB = 1;

export type LiveChannelTag = 0 | 1;

export interface LiveCitation {
  meeting_id?: string;
  chunk_id?: string;
  start_ms?: number;
  end_ms?: number;
  speaker?: string | null;
}

export type ServerLiveMessage =
  | {
      type: "status";
      protocol_version: string;
      state: string;
      meeting_id?: string | null;
      message?: string | null;
    }
  | {
      type: "session_resumed";
      protocol_version: string;
      meeting_id: string;
      last_seq: number;
      cursor_ms: number;
    }
  | {
      type: "caption_partial";
      protocol_version: string;
      speaker: string;
      channel: "mic" | "tab";
      start_ms: number;
      end_ms: number;
      text: string;
    }
  | {
      type: "caption_final";
      protocol_version: string;
      speaker: string;
      channel: "mic" | "tab";
      start_ms: number;
      end_ms: number;
      text: string;
      sequence_num: number;
    }
  | {
      type: "item_candidate";
      protocol_version: string;
      candidate_id: string;
      item_type: "action_item" | "decision" | "open_question";
      text: string;
      judge_score: number;
      timestamp_start_ms: number;
      timestamp_end_ms: number;
      decision_detected: boolean;
      advisory_only: boolean;
    }
  | {
      type: "qa_answer";
      protocol_version: string;
      question: string;
      answer: string;
      citations: LiveCitation[];
      delivery: "text";
    }
  | {
      type: "degraded";
      protocol_version: string;
      reason: string;
      window_seconds: number;
      queue_depth: number;
    }
  | {
      type: "error";
      protocol_version: string;
      code: string;
      message: string;
    };

export function encodeAudioFrame(
  seq: number,
  channel: LiveChannelTag,
  pcm16: Int16Array,
): ArrayBuffer {
  const byteLength = pcm16.byteLength;
  const buffer = new ArrayBuffer(5 + byteLength);
  const view = new DataView(buffer);
  view.setUint32(0, seq >>> 0, false);
  view.setUint8(4, channel);
  const target = new Uint8Array(buffer, 5);
  target.set(new Uint8Array(pcm16.buffer, pcm16.byteOffset, pcm16.byteLength));
  return buffer;
}

export function decodeAudioHeader(buffer: ArrayBuffer): { seq: number; channel: number } {
  if (buffer.byteLength < 5) {
    throw new Error("Audio frame shorter than 5 bytes");
  }
  const view = new DataView(buffer);
  return {
    seq: view.getUint32(0, false),
    channel: view.getUint8(4),
  };
}
