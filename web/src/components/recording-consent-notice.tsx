"use client";

import * as React from "react";
import { ShieldAlert } from "lucide-react";

export interface RecordingConsentNoticeProps {
  acknowledged: boolean;
  onAcknowledgeChange: (checked: boolean) => void;
  contextLabel?: string;
}

export function RecordingConsentNotice({
  acknowledged,
  onAcknowledgeChange,
  contextLabel = "upload",
}: RecordingConsentNoticeProps): React.JSX.Element {
  return (
    <div
      role="region"
      aria-label="Recording consent notice"
      className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm"
    >
      <div className="flex items-start gap-2">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
        <div className="space-y-2">
          <p className="font-medium text-amber-800 dark:text-amber-200">
            Recording Consent Required
          </p>
          <p className="text-xs text-muted-foreground">
            Confirm all meeting participants were notified and consented to recording and automated
            transcription before continuing this {contextLabel}.
          </p>
          <label className="flex cursor-pointer items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(event) => onAcknowledgeChange(event.target.checked)}
              className="h-4 w-4 rounded border-border"
            />
            <span>I confirm all participants gave consent to be recorded.</span>
          </label>
        </div>
      </div>
    </div>
  );
}
