# ADR-0035: Upload Status Tracking via TanStack Query Polling

- **Status:** Accepted
- **Context:** After audio upload, meetings progress asynchronously through 8 batch pipeline stages over seconds to minutes. The UI needs live status updates without premature WebSocket complexity (reserved for Phase 4).
- **Options considered:**
  - *Adaptive polling via TanStack Query (`refetchInterval: 2000ms` while status is active, stops on `awaiting_approval`/`finalized`/`failed`)* — Pros: trivial, stateless, survives refreshes/proxies/load balancers cleanly, zero duplicate transport code before Phase 4 WebSockets. Cons: minor periodic GET load during active jobs.
  - *Server-Sent Events (SSE)* — Pros: push updates. Cons: extra connection management and auth-header edge cases through proxies for a batch workflow.
- **Decision:** Poll `GET /api/v1/orgs/{org_id}/meetings/{meeting_id}/status` every 2 seconds while status is in active pipeline states and halt automatically upon reaching a terminal/review state.
- **Why:** Simplest, most resilient UX for batch jobs; avoids building throwaway streaming infra ahead of Phase 4's real WebSocket gateway.
- **Consequences:** Server handles tiny indexed primary-key queries during active jobs with zero open idle sockets.
- **Revisit-when:** Phase 4 introduces WebSockets for live meetings (can optionally push batch status events over the same channel).
