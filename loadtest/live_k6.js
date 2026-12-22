import ws from "k6/ws";
import http from "k6/http";
import { check, sleep } from "k6";
import { Counter, Trend } from "k6/metrics";

const captionLatency = new Trend("meetmind_caption_latency_ms");
const wsErrors = new Counter("meetmind_ws_errors");
const framesSent = new Counter("meetmind_frames_sent");

const BASE_HTTP = __ENV.BASE_HTTP || "http://localhost:8000";
const BASE_WS = __ENV.BASE_WS || "ws://localhost:8000/api/v1/live/ws";
const VUS = Number(__ENV.VUS || "10");

export const options = {
  scenarios: {
    live_sessions: {
      executor: "constant-vus",
      vus: VUS,
      duration: __ENV.DURATION || "20s",
    },
  },
  thresholds: {
    meetmind_caption_latency_ms: ["p(95)<4000"],
    meetmind_ws_errors: ["count<5"],
  },
};

function makePcmFrame(seq, channel, bytesLen) {
  const buf = new ArrayBuffer(5 + bytesLen);
  const view = new DataView(buf);
  view.setUint32(0, seq, false);
  view.setUint8(4, channel);
  return buf;
}

export default function () {
  const email = __ENV.DEMO_EMAIL || "owner@meetmind.example.com";
  const password = __ENV.DEMO_PASSWORD || "DemoPassword123!";
  const loginRes = http.post(
    `${BASE_HTTP}/api/v1/auth/login`,
    JSON.stringify({ email, password }),
    { headers: { "Content-Type": "application/json" } },
  );
  if (loginRes.status !== 200) {
    wsErrors.add(1);
    return;
  }
  const token = loginRes.json("tokens.access_token");
  const orgRes = http.get(`${BASE_HTTP}/api/v1/orgs`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const orgId = orgRes.json("0.id");
  const meetRes = http.post(
    `${BASE_HTTP}/api/v1/orgs/${orgId}/meetings`,
    JSON.stringify({ title: `k6-live-${__VU}-${__ITER}`, consent_recorded: false }),
    { headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" } },
  );
  const meetingId = meetRes.json("id");

  const startMs = Date.now();
  const res = ws.connect(BASE_WS, {}, (socket) => {
    socket.on("open", () => {
      socket.send(JSON.stringify({ type: "auth", token }));
      socket.send(
        JSON.stringify({
          type: "start",
          meeting_id: meetingId,
          consent_notice_version: "2026-01",
        }),
      );
      let seq = 0;
      socket.setInterval(() => {
        seq += 1;
        socket.sendBinary(makePcmFrame(seq, seq % 2, 16000));
        framesSent.add(1);
        if (seq >= 4) {
          socket.send(JSON.stringify({ type: "question", text: "What was decided?" }));
          socket.send(JSON.stringify({ type: "stop" }));
        }
      }, 1000);
    });

    socket.on("message", (raw) => {
      const msg = JSON.parse(raw);
      if (msg.type === "caption_partial" || msg.type === "caption_final") {
        captionLatency.add(Date.now() - startMs);
      }
      if (msg.type === "status" && msg.state === "handoff_enqueued") {
        socket.close();
      }
      if (msg.type === "error") {
        wsErrors.add(1);
      }
    });

    socket.on("error", () => wsErrors.add(1));
  });

  check(res, { "ws status 101": (r) => r && r.status === 101 });
  sleep(1);
}
