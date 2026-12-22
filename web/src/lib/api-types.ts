export interface paths {
  "/health/live": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["liveness_health_live_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/health/ready": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["readiness_health_ready_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/auth/register": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["register_api_v1_auth_register_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/auth/login": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["login_api_v1_auth_login_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/auth/refresh": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["refresh_api_v1_auth_refresh_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/auth/logout": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["logout_api_v1_auth_logout_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/auth/me": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["me_api_v1_auth_me_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_orgs_api_v1_orgs_get"];
    put?: never;

    post: operations["create_org_api_v1_orgs_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/invitations/accept": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["accept_invitation_api_v1_orgs_invitations_accept_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_org_api_v1_orgs__org_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;

    patch: operations["update_org_api_v1_orgs__org_id__patch"];
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/members": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_members_api_v1_orgs__org_id__members_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/invitations": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["invite_member_api_v1_orgs__org_id__invitations_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/members/{user_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    post?: never;

    delete: operations["remove_member_api_v1_orgs__org_id__members__user_id__delete"];
    options?: never;
    head?: never;

    patch: operations["update_member_role_api_v1_orgs__org_id__members__user_id__patch"];
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_meetings_api_v1_orgs__org_id__meetings_get"];
    put?: never;

    post: operations["create_meeting_api_v1_orgs__org_id__meetings_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_meeting_api_v1_orgs__org_id__meetings__meeting_id__get"];
    put?: never;
    post?: never;

    delete: operations["delete_meeting_api_v1_orgs__org_id__meetings__meeting_id__delete"];
    options?: never;
    head?: never;

    patch: operations["update_meeting_api_v1_orgs__org_id__meetings__meeting_id__patch"];
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_meeting_permissions_api_v1_orgs__org_id__meetings__meeting_id__permissions_get"];
    put?: never;

    post: operations["upsert_meeting_permission_api_v1_orgs__org_id__meetings__meeting_id__permissions_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions/{user_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    post?: never;

    delete: operations["revoke_meeting_permission_api_v1_orgs__org_id__meetings__meeting_id__permissions__user_id__delete"];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload-url": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["create_upload_url_api_v1_orgs__org_id__meetings__meeting_id__upload_url_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["upload_audio_api_v1_orgs__org_id__meetings__meeting_id__upload_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/process": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["process_meeting_api_v1_orgs__org_id__meetings__meeting_id__process_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/status": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_meeting_status_api_v1_orgs__org_id__meetings__meeting_id__status_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/transcript": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_meeting_transcript_api_v1_orgs__org_id__meetings__meeting_id__transcript_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_meeting_items_api_v1_orgs__org_id__meetings__meeting_id__items_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/summary": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_meeting_summary_api_v1_orgs__org_id__meetings__meeting_id__summary_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/approve": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["approve_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__approve_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/reject": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["reject_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__reject_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;

    patch: operations["edit_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__patch"];
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/revisions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_item_revisions_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__revisions_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/bulk-approve": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["bulk_approve_items_api_v1_orgs__org_id__meetings__meeting_id__items_bulk_approve_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/finalize": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["finalize_meeting_api_v1_orgs__org_id__meetings__meeting_id__finalize_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/meetings/{meeting_id}/embeddings": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_meeting_embeddings_api_v1_orgs__org_id__meetings__meeting_id__embeddings_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/metrics/kappa": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_org_kappa_api_v1_orgs__org_id__metrics_kappa_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/qa/ask": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["ask_text_api_v1_orgs__org_id__qa_ask_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/qa/ask/voice": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["ask_voice_api_v1_orgs__org_id__qa_ask_voice_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/qa/tts/{cache_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_tts_audio_api_v1_orgs__org_id__qa_tts__cache_id__get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/qa/sessions": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_qa_sessions_api_v1_orgs__org_id__qa_sessions_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/qa/sessions/{session_id}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_qa_session_api_v1_orgs__org_id__qa_sessions__session_id__get"];
    put?: never;
    post?: never;

    delete: operations["delete_qa_session_api_v1_orgs__org_id__qa_sessions__session_id__delete"];
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/audit-logs": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["list_audit_logs_api_v1_orgs__org_id__audit_logs_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/quota": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_quota_api_v1_orgs__org_id__quota_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;

    patch: operations["update_quota_api_v1_orgs__org_id__quota_patch"];
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/usage": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_usage_api_v1_orgs__org_id__usage_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/usage/flush": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;

    post: operations["flush_usage_api_v1_orgs__org_id__usage_flush_post"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/orgs/{org_id}/policy": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };

    get: operations["get_policy_api_v1_orgs__org_id__policy_get"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;

    patch: operations["update_policy_api_v1_orgs__org_id__policy_patch"];
    trace?: never;
  };
}
export type webhooks = Record<string, never>;
export interface components {
  schemas: {
    AcceptInvitationRequest: {
      token: string;
    };

    AuditLogListResponse: {
      items: components["schemas"]["AuditLogResponse"][];
      page: components["schemas"]["PageMeta"];
    };

    AuditLogResponse: {
      id: string;

      org_id: string | null;

      actor_user_id: string | null;

      action: string;

      resource_type: string;

      resource_id: string | null;

      request_id: string | null;

      ip_address: string | null;

      details: {
        [key: string]: unknown;
      };

      created_at: string;
    };

    AuthResponse: {
      user: components["schemas"]["UserResponse"];
      tokens: components["schemas"]["TokenPairResponse"];
    };

    Body_ask_voice_api_v1_orgs__org_id__qa_ask_voice_post: {
      file: string;

      delivery: components["schemas"]["QADelivery"];

      session_id?: string | null;

      include_drafts: boolean;
    };

    Body_upload_audio_api_v1_orgs__org_id__meetings__meeting_id__upload_post: {
      file: string;
    };

    BulkApproveRequest: {
      item_types?: string[] | null;
    };

    BulkApproveResponse: {
      meeting_id: string;

      approved_count: number;
    };

    DiarizationStatus: "pending" | "completed" | "skipped_no_token" | "failed_fallback";

    EmbeddingMetaResponse: {
      id: string;

      org_id: string;

      meeting_id: string;

      transcript_segment_id: string | null;

      source_type: string;

      source_id: string;

      content: string;

      start_ms: number;

      end_ms: number;

      speaker_label: string | null;

      model_name: string;
    };

    ExtractedItemStatus: "draft" | "approved" | "rejected" | "completed" | "resolved";

    FinalizeResponse: {
      meeting_id: string;
      status: components["schemas"]["MeetingStatus"];

      embeddings_created: number;
    };

    FlushUsageResponse: {
      org_id: string;

      flushed_buckets: number;
    };

    HTTPValidationError: {
      detail?: components["schemas"]["ValidationError"][];
    };

    HealthResponse: {
      status: string;

      app: string;

      environment: string;
    };

    InvitationResponse: {
      id: string;

      org_id: string;

      email: string;
      role: components["schemas"]["OrgRole"];

      expires_at: string;

      accepted_at: string | null;

      invite_token?: string | null;
    };

    InviteMemberRequest: {
      email: string;

      role: components["schemas"]["OrgRole"];
    };

    ItemEditRequest: {
      text?: string | null;

      assignee_name?: string | null;

      due_date?: string | null;

      rationale?: string | null;

      reason?: string | null;
    };

    ItemRejectRequest: {
      reason?: string | null;
    };

    ItemRevisionResponse: {
      id: string;

      item_type: string;

      item_id: string;

      revision: number;

      previous_payload: {
        [key: string]: unknown;
      };

      new_payload: {
        [key: string]: unknown;
      };

      edited_by: string | null;

      reason: string | null;

      created_at: string;
    };

    JobResponse: {
      created_at: string;

      updated_at: string;

      id: string;
      status: components["schemas"]["PipelineJobStatus"];

      current_stage: string | null;

      attempt: number;

      error_message: string | null;

      started_at: string | null;

      completed_at: string | null;
    };

    KappaResponse: {
      org_id: string;

      item_type: string | null;

      kappa: number | null;

      sample_size: number;

      observed_agreement: number | null;

      expected_agreement: number | null;

      reason: string | null;
    };

    LLMUsageSummary: {
      total_calls: number;

      total_prompt_tokens: number;

      total_completion_tokens: number;

      total_cost_usd: number;
    };

    LoginRequest: {
      email: string;

      password: string;
    };

    LogoutRequest: {
      refresh_token?: string | null;
    };

    MeResponse: {
      user: components["schemas"]["UserResponse"];

      memberships: components["schemas"]["MembershipSummary"][];
    };

    MeetingCreateRequest: {
      title: string;

      description?: string | null;

      duration_seconds: number;

      audio_size_bytes: number;

      consent_recorded: boolean;

      scheduled_at?: string | null;
    };

    MeetingItemsResponse: {
      meeting_id: string;

      action_items: components["schemas"]["VerifiedItemResponse"][];

      decisions: components["schemas"]["VerifiedItemResponse"][];

      open_questions: components["schemas"]["VerifiedItemResponse"][];
    };

    MeetingPermissionResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      meeting_id: string;

      user_id: string;
      role: components["schemas"]["MeetingRole"];

      granted_by: string;
    };

    MeetingPermissionUpsertRequest: {
      user_id: string;
      role: components["schemas"]["MeetingRole"];
    };

    MeetingResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      org_id: string;

      created_by: string;

      title: string;

      description: string | null;
      status: components["schemas"]["MeetingStatus"];

      duration_seconds: number;

      audio_size_bytes: number;

      audio_storage_key: string | null;

      audio_purged: boolean;

      audio_purged_at?: string | null;

      transcript_purged: boolean;

      consent_recorded: boolean;

      scheduled_at: string | null;

      started_at: string | null;

      ended_at: string | null;
    };

    MeetingRole: "owner" | "editor" | "viewer";

    MeetingStatus:
      | "created"
      | "uploaded"
      | "transcribing"
      | "diarizing"
      | "analyzing"
      | "reviewing"
      | "awaiting_approval"
      | "finalized"
      | "failed";

    MeetingStatusResponse: {
      meeting_id: string;
      status: components["schemas"]["MeetingStatus"];
      latest_job: components["schemas"]["JobResponse"] | null;

      stages: components["schemas"]["StageRunResponse"][];

      transitions: components["schemas"]["TransitionResponse"][];
      llm_usage: components["schemas"]["LLMUsageSummary"];
    };

    MeetingSummaryResponse: {
      meeting_id: string;

      summary: string | null;

      summary_prompt_version: string | null;

      overall_sentiment: string | null;

      overall_sentiment_score: number | null;
    };

    MeetingUpdateRequest: {
      title?: string | null;

      description?: string | null;
      status?: components["schemas"]["MeetingStatus"] | null;

      duration_seconds?: number | null;

      audio_size_bytes?: number | null;

      consent_recorded?: boolean | null;

      scheduled_at?: string | null;

      started_at?: string | null;

      ended_at?: string | null;
    };

    MembershipSummary: {
      org_id: string;

      org_name: string;

      org_slug: string;
      role: components["schemas"]["OrgRole"];
    };

    MessageResponse: {
      message: string;
    };

    OrgCreateRequest: {
      name: string;

      slug: string;
    };

    OrgMemberResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      org_id: string;

      user_id: string;

      email: string;

      full_name: string;
      role: components["schemas"]["OrgRole"];
    };

    OrgPolicyResponse: {
      created_at: string;

      updated_at: string;

      org_id: string;

      pii_redaction_enabled: boolean;
      pii_mode: components["schemas"]["PIIMode"];

      redacted_entity_types: string[];

      require_approval_agents: string[];

      judge_enabled: boolean;

      judge_threshold: number;

      injection_llm_classifier_enabled: boolean;

      live_confidence_threshold: number;

      consent_required: boolean;

      retention_days: number;

      audio_retention_days: number;

      transcript_retention_days: number | null;
    };

    OrgPolicyUpdateRequest: {
      pii_redaction_enabled?: boolean | null;
      pii_mode?: components["schemas"]["PIIMode"] | null;

      redacted_entity_types?: string[] | null;

      require_approval_agents?: string[] | null;

      judge_enabled?: boolean | null;

      judge_threshold?: number | null;

      injection_llm_classifier_enabled?: boolean | null;

      live_confidence_threshold?: number | null;

      consent_required?: boolean | null;

      retention_days?: number | null;

      audio_retention_days?: number | null;

      transcript_retention_days?: number | null;
    };

    OrgResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      name: string;

      slug: string;

      created_by: string;
    };

    OrgRole: "owner" | "admin" | "member" | "guest";

    OrgUpdateRequest: {
      name?: string | null;
    };

    PIIMode: "redact" | "mask" | "off";

    PageMeta: {
      total: number;

      limit: number;

      offset: number;
    };

    PipelineJobStatus: "pending" | "running" | "completed" | "failed";

    QAAskRequest: {
      question: string;

      session_id?: string | null;

      delivery: components["schemas"]["QADelivery"];

      include_drafts: boolean;

      meeting_ids?: string[] | null;

      date_from?: string | null;

      date_to?: string | null;

      speaker?: string | null;
    };

    QACitation: {
      meeting_id: string;

      chunk_id: string;

      start_ms: number;

      end_ms: number;

      speaker?: string | null;
    };

    QADelivery: "text" | "speech";

    QAMessageResponse: {
      id: string;

      session_id: string;

      question: string;
      question_source: components["schemas"]["QAQuestionSource"];

      answer: string;

      insufficient_evidence: boolean;

      citations: components["schemas"]["QACitation"][];
      delivery: components["schemas"]["QADelivery"];

      tts_audio_url?: string | null;

      retrieval_debug: {
        [key: string]: unknown;
      };

      latency_ms: number;

      created_at: string;
    };

    QAQuestionSource: "text" | "voice";

    QASessionDetailResponse: {
      session: components["schemas"]["QASessionSummaryResponse"];

      messages: components["schemas"]["QAMessageResponse"][];
    };

    QASessionSummaryResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      org_id: string;

      user_id: string;

      title: string | null;
    };

    QuotaResponse: {
      created_at: string;

      updated_at: string;

      org_id: string;

      max_meeting_minutes: number;

      max_storage_bytes: number;

      max_requests: number;

      max_voice_seconds: number;
    };

    QuotaUpdateRequest: {
      max_meeting_minutes?: number | null;

      max_storage_bytes?: number | null;

      max_requests?: number | null;

      max_voice_seconds?: number | null;
    };

    ReadinessResponse: {
      status: string;

      database: string;

      redis: string;
    };

    RefreshRequest: {
      refresh_token: string;
    };

    RegisterRequest: {
      email: string;

      full_name: string;

      password: string;
    };

    ReviewVerdict: "supported" | "partially_supported" | "unsupported";

    StageRunResponse: {
      id: string;

      stage: string;
      status: components["schemas"]["StageStatus"];

      attempt: number;

      duration_ms: number;

      error_message: string | null;

      metadata_json: {
        [key: string]: unknown;
      };

      started_at: string | null;

      completed_at: string | null;
    };

    StageStatus: "pending" | "running" | "completed" | "failed" | "skipped";

    TokenPairResponse: {
      access_token: string;

      refresh_token: string;

      token_type: string;

      expires_in: number;
    };

    TranscriptResponse: {
      id: string;

      meeting_id: string;

      language: string | null;

      model_name: string;
      diarization_status: components["schemas"]["DiarizationStatus"];

      speaker_count: number;

      segments: components["schemas"]["TranscriptSegmentResponse"][];
    };

    TranscriptSegmentResponse: {
      id: string;

      speaker_label: string;

      start_ms: number;

      end_ms: number;

      text: string;

      redacted_text: string | null;

      confidence: number | null;

      sequence_num: number;

      is_quarantined: boolean;

      quarantine_reason: string | null;

      sentiment_label: string | null;

      sentiment_score: number | null;
    };

    TransitionResponse: {
      id: string;

      from_status: string;

      to_status: string;

      actor_user_id: string | null;

      reason: string | null;

      created_at: string;
    };

    UpdateMemberRoleRequest: {
      role: components["schemas"]["OrgRole"];
    };

    UploadAudioResponse: {
      meeting_id: string;
      status: components["schemas"]["MeetingStatus"];

      storage_key: string;

      duration_seconds: number;

      audio_size_bytes: number;

      job_id?: string | null;
    };

    UploadUrlRequest: {
      filename: string;

      content_type: string;
    };

    UploadUrlResponse: {
      storage_key: string;

      upload_url: string;

      expires_seconds: number;
    };

    UsageSummaryResponse: {
      org_id: string;

      period_date: string;

      meeting_minutes_used: number;

      meeting_minutes_limit: number;

      storage_bytes_used: number;

      storage_bytes_limit: number;

      requests_used_today: number;

      requests_limit: number;

      voice_seconds_used: number;

      voice_seconds_limit: number;

      pending_redis_meeting_minutes: number;

      pending_redis_storage_bytes: number;

      pending_redis_requests: number;

      pending_redis_voice_seconds: number;
    };

    UserResponse: {
      created_at: string;

      updated_at: string;

      id: string;

      email: string;

      full_name: string;

      is_active: boolean;
    };

    ValidationError: {
      loc: (string | number)[];

      msg: string;

      type: string;

      input?: unknown;

      ctx?: Record<string, never>;
    };

    VerifiedItemResponse: {
      id: string;

      item_type: string;

      text: string;

      redacted_text: string | null;

      assignee_name?: string | null;

      due_date?: string | null;

      rationale?: string | null;

      segment_ids: string[];

      timestamp_start_ms: number;

      timestamp_end_ms: number;

      source_quote: string;
      status: components["schemas"]["ExtractedItemStatus"];

      prompt_version: string | null;
      review_verdict: components["schemas"]["ReviewVerdict"] | null;

      review_reason: string | null;

      judge_score: number | null;

      judge_faithfulness: number | null;

      judge_specificity: number | null;

      judge_completeness: number | null;

      judge_rationale: string | null;

      judge_model: string | null;

      judge_prompt_version: string | null;

      needs_review: boolean;

      revision: number;

      is_finalized: boolean;
    };
  };
  responses: never;
  parameters: never;
  requestBodies: never;
  headers: never;
  pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
  liveness_health_live_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HealthResponse"];
        };
      };
    };
  };
  readiness_health_ready_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ReadinessResponse"];
        };
      };
    };
  };
  register_api_v1_auth_register_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["RegisterRequest"];
      };
    };
    responses: {
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["AuthResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  login_api_v1_auth_login_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["LoginRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["AuthResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  refresh_api_v1_auth_refresh_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["RefreshRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["TokenPairResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  logout_api_v1_auth_logout_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["LogoutRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MessageResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  me_api_v1_auth_me_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeResponse"];
        };
      };
    };
  };
  list_orgs_api_v1_orgs_get: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgResponse"][];
        };
      };
    };
  };
  create_org_api_v1_orgs_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["OrgCreateRequest"];
      };
    };
    responses: {
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  accept_invitation_api_v1_orgs_invitations_accept_post: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["AcceptInvitationRequest"];
      };
    };
    responses: {
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgMemberResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_org_api_v1_orgs__org_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  update_org_api_v1_orgs__org_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["OrgUpdateRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_members_api_v1_orgs__org_id__members_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgMemberResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  invite_member_api_v1_orgs__org_id__invitations_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["InviteMemberRequest"];
      };
    };
    responses: {
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["InvitationResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  remove_member_api_v1_orgs__org_id__members__user_id__delete: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        user_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  update_member_role_api_v1_orgs__org_id__members__user_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        user_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["UpdateMemberRoleRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgMemberResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_meetings_api_v1_orgs__org_id__meetings_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  create_meeting_api_v1_orgs__org_id__meetings_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["MeetingCreateRequest"];
      };
    };
    responses: {
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_meeting_api_v1_orgs__org_id__meetings__meeting_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  delete_meeting_api_v1_orgs__org_id__meetings__meeting_id__delete: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        meeting_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  update_meeting_api_v1_orgs__org_id__meetings__meeting_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["MeetingUpdateRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_meeting_permissions_api_v1_orgs__org_id__meetings__meeting_id__permissions_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingPermissionResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  upsert_meeting_permission_api_v1_orgs__org_id__meetings__meeting_id__permissions_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["MeetingPermissionUpsertRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingPermissionResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  revoke_meeting_permission_api_v1_orgs__org_id__meetings__meeting_id__permissions__user_id__delete: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        user_id: string;
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  create_upload_url_api_v1_orgs__org_id__meetings__meeting_id__upload_url_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["UploadUrlRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UploadUrlResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  upload_audio_api_v1_orgs__org_id__meetings__meeting_id__upload_post: {
    parameters: {
      query?: {
        sync?: boolean;
      };
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "multipart/form-data": components["schemas"]["Body_upload_audio_api_v1_orgs__org_id__meetings__meeting_id__upload_post"];
      };
    };
    responses: {
      202: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UploadAudioResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  process_meeting_api_v1_orgs__org_id__meetings__meeting_id__process_post: {
    parameters: {
      query?: {
        force?: boolean;
        sync?: boolean;
      };
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["JobResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_meeting_status_api_v1_orgs__org_id__meetings__meeting_id__status_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingStatusResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_meeting_transcript_api_v1_orgs__org_id__meetings__meeting_id__transcript_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["TranscriptResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_meeting_items_api_v1_orgs__org_id__meetings__meeting_id__items_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingItemsResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_meeting_summary_api_v1_orgs__org_id__meetings__meeting_id__summary_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["MeetingSummaryResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  approve_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__approve_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        item_type: string;
        item_id: string;
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["VerifiedItemResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  reject_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__reject_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        item_type: string;
        item_id: string;
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["ItemRejectRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["VerifiedItemResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  edit_meeting_item_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        item_type: string;
        item_id: string;
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["ItemEditRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["VerifiedItemResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_item_revisions_api_v1_orgs__org_id__meetings__meeting_id__items__item_type___item_id__revisions_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        item_type: string;
        item_id: string;
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ItemRevisionResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  bulk_approve_items_api_v1_orgs__org_id__meetings__meeting_id__items_bulk_approve_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["BulkApproveRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["BulkApproveResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  finalize_meeting_api_v1_orgs__org_id__meetings__meeting_id__finalize_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["FinalizeResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_meeting_embeddings_api_v1_orgs__org_id__meetings__meeting_id__embeddings_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
        meeting_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["EmbeddingMetaResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_org_kappa_api_v1_orgs__org_id__metrics_kappa_get: {
    parameters: {
      query?: {
        item_type?: string | null;
      };
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["KappaResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  ask_text_api_v1_orgs__org_id__qa_ask_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["QAAskRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QAMessageResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  ask_voice_api_v1_orgs__org_id__qa_ask_voice_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "multipart/form-data": components["schemas"]["Body_ask_voice_api_v1_orgs__org_id__qa_ask_voice_post"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QAMessageResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_tts_audio_api_v1_orgs__org_id__qa_tts__cache_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        cache_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": unknown;
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_qa_sessions_api_v1_orgs__org_id__qa_sessions_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QASessionSummaryResponse"][];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_qa_session_api_v1_orgs__org_id__qa_sessions__session_id__get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        session_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QASessionDetailResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  delete_qa_session_api_v1_orgs__org_id__qa_sessions__session_id__delete: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        session_id: string;
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  list_audit_logs_api_v1_orgs__org_id__audit_logs_get: {
    parameters: {
      query?: {
        action?: string | null;
        resource_type?: string | null;
        limit?: number;
        offset?: number;
      };
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["AuditLogListResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_quota_api_v1_orgs__org_id__quota_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QuotaResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  update_quota_api_v1_orgs__org_id__quota_patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["QuotaUpdateRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["QuotaResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_usage_api_v1_orgs__org_id__usage_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["UsageSummaryResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  flush_usage_api_v1_orgs__org_id__usage_flush_post: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["FlushUsageResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  get_policy_api_v1_orgs__org_id__policy_get: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgPolicyResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
  update_policy_api_v1_orgs__org_id__policy_patch: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        org_id: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["OrgPolicyUpdateRequest"];
      };
    };
    responses: {
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["OrgPolicyResponse"];
        };
      };

      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HTTPValidationError"];
        };
      };
    };
  };
}
