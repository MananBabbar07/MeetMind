export interface ApiErrorBody {
  code: string;
  message: string;
  request_id?: string | null;
  details?: unknown;
}

export interface MembershipSummary {
  org_id: string;
  org_name: string;
  org_slug: string;
  role: "owner" | "admin" | "member" | "guest";
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
}

export interface SessionState {
  user: UserProfile;
  memberships: MembershipSummary[];
  access_token: string;
}

export interface OrgItem {
  id: string;
  name: string;
  slug: string;
  created_by: string;
}

export interface OrgMember {
  id: string;
  org_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: "owner" | "admin" | "member" | "guest";
}

export interface MeetingItem {
  id: string;
  org_id: string;
  created_by: string;
  title: string;
  description: string | null;
  status: string;
  duration_seconds: number;
  audio_size_bytes: number;
  audio_purged: boolean;
  transcript_purged: boolean;
  consent_recorded: boolean;
  created_at: string;
}

export interface StageRun {
  id: string;
  stage: string;
  status: string;
  attempt: number;
  duration_ms: number;
  error_message: string | null;
}

export interface MeetingStatusDetail {
  meeting_id: string;
  status: string;
  stages: StageRun[];
  llm_usage: {
    total_calls: number;
    total_prompt_tokens: number;
    total_completion_tokens: number;
    total_cost_usd: number;
  };
}

export interface TranscriptSegmentItem {
  id: string;
  speaker_label: string;
  start_ms: number;
  end_ms: number;
  text: string;
  redacted_text: string | null;
  is_quarantined: boolean;
  quarantine_reason: string | null;
  sentiment_label: string | null;
  sentiment_score: number | null;
}

export interface TranscriptDetail {
  id: string;
  meeting_id: string;
  language: string | null;
  model_name: string;
  diarization_status: string;
  speaker_count: number;
  segments: TranscriptSegmentItem[];
}

export interface VerifiedItem {
  id: string;
  item_type: "action_item" | "decision" | "open_question";
  text: string;
  redacted_text: string | null;
  assignee_name: string | null;
  rationale: string | null;
  timestamp_start_ms: number;
  timestamp_end_ms: number;
  source_quote: string;
  status: string;
  review_verdict: string | null;
  review_reason: string | null;
  judge_score: number | null;
  judge_faithfulness: number | null;
  judge_specificity: number | null;
  judge_completeness: number | null;
  judge_rationale: string | null;
  needs_review: boolean;
  revision: number;
  is_finalized: boolean;
}

export interface MeetingItemsDetail {
  meeting_id: string;
  action_items: VerifiedItem[];
  decisions: VerifiedItem[];
  open_questions: VerifiedItem[];
}

export interface MeetingSummaryDetail {
  meeting_id: string;
  summary: string | null;
  summary_prompt_version: string | null;
  overall_sentiment: string | null;
  overall_sentiment_score: number | null;
}

export interface ItemRevision {
  id: string;
  revision: number;
  previous_payload: Record<string, unknown>;
  new_payload: Record<string, unknown>;
  reason: string | null;
  created_at: string;
}

export interface QACitation {
  meeting_id: string;
  chunk_id: string;
  start_ms: number;
  end_ms: number;
  speaker: string | null;
}

export interface QAMessage {
  id: string;
  session_id: string;
  question: string;
  question_source: "text" | "voice";
  answer: string;
  insufficient_evidence: boolean;
  citations: QACitation[];
  delivery: "text" | "speech";
  tts_audio_url: string | null;
  latency_ms: number;
  created_at: string;
}

export interface QASessionSummary {
  id: string;
  org_id: string;
  title: string | null;
  created_at: string;
}

export interface QASessionDetail {
  session: QASessionSummary;
  messages: QAMessage[];
}

export interface AuditLogEntry {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  actor_user_id: string | null;
  created_at: string;
  details: Record<string, unknown>;
}

export interface OrgPolicy {
  org_id: string;
  pii_redaction_enabled: boolean;
  pii_mode: "redact" | "mask" | "off";
  redacted_entity_types: string[];
  require_approval_agents: string[];
  judge_enabled: boolean;
  judge_threshold: number;
  consent_required: boolean;
  audio_retention_days: number;
  transcript_retention_days: number | null;
}

export interface OrgUsage {
  org_id: string;
  meeting_minutes_used: number;
  meeting_minutes_limit: number;
  storage_bytes_used: number;
  storage_bytes_limit: number;
  requests_used_today: number;
  requests_limit: number;
  voice_seconds_used: number;
  voice_seconds_limit: number;
}

export interface KappaStats {
  org_id: string;
  item_type: string | null;
  kappa: number | null;
  sample_size: number;
  observed_agreement: number | null;
  expected_agreement: number | null;
  reason: string | null;
}
