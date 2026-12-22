import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RecordingConsentNotice } from "@/components/recording-consent-notice";

describe("RecordingConsentNotice", () => {
  it("renders notice and toggles acknowledgment", () => {
    const onChange = vi.fn();
    render(<RecordingConsentNotice acknowledged={false} onAcknowledgeChange={onChange} />);
    expect(screen.getByText("Recording Consent Required")).toBeInTheDocument();
    const checkbox = screen.getByRole("checkbox");
    expect(checkbox).not.toBeChecked();
  });
});
