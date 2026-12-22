import { describe, expect, it } from "vitest";
import { downsampleToPcm16 } from "@/lib/live-client/resampler";

describe("downsampleToPcm16", () => {
  it("converts 48kHz float32 audio to 16kHz int16 pcm", () => {
    const input = new Float32Array(4800).fill(0.5);
    const out = downsampleToPcm16(input, 48000, 16000);
    expect(out.length).toBe(1600);
    expect(out[0]).toBeGreaterThan(16000);
  });

  it("clamps out-of-range samples safely", () => {
    const input = new Float32Array([2.0, -2.0, 0.0]);
    const out = downsampleToPcm16(input, 16000, 16000);
    expect(out[0]).toBe(32767);
    expect(out[1]).toBe(-32768);
    expect(out[2]).toBe(0);
  });

  it("returns empty array for empty input", () => {
    expect(downsampleToPcm16(new Float32Array(0), 16000).length).toBe(0);
  });
});
