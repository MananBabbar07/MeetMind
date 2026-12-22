import { describe, expect, it } from "vitest";
import { formatBytes, formatTimestamp, isActiveMeetingStatus } from "@/lib/format";

describe("format helpers", () => {
  it("formats timestamps accurately", () => {
    expect(formatTimestamp(0)).toBe("00:00");
    expect(formatTimestamp(65_000)).toBe("01:05");
    expect(formatTimestamp(-100)).toBe("00:00");
  });

  it("formats byte sizes", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(2 * 1024 * 1024)).toBe("2.0 MB");
  });

  it("identifies active pipeline statuses", () => {
    expect(isActiveMeetingStatus("transcribing")).toBe(true);
    expect(isActiveMeetingStatus("analyzing")).toBe(true);
    expect(isActiveMeetingStatus("finalized")).toBe(false);
    expect(isActiveMeetingStatus("failed")).toBe(false);
  });
});
