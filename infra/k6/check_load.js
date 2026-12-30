import http from "k6/http";
import { check } from "k6";

// Usage:
//   k6 run -e BASE_URL=http://127.0.0.1:8000 -e EVIDENCE_ID=<uuid> infra/k6/check_load.js
// Assumes a seeded 100k-row evidence table and a cache-warmed /checks payload.
export const options = {
  scenarios: {
    check_cache_hit: {
      executor: "constant-vus",
      vus: 10,
      duration: "30s",
      exec: "checkCacheHit",
    },
    evidence_query_n100k: {
      executor: "constant-vus",
      vus: 50,
      duration: "30s",
      exec: "evidenceQuery",
      startTime: "35s",
    },
  },
  thresholds: {
    "http_req_duration{scenario:check_cache_hit}": ["p(95)<250"],
    "http_req_duration{scenario:evidence_query_n100k}": ["p(95)<200"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const EVIDENCE_ID = __ENV.EVIDENCE_ID || "";
const CHECK_BODY = JSON.stringify({
  kind: "message",
  text: "Share OTP now, your bank account is blocked",
});

export function setup() {
  const registered = http.post(
    `${BASE_URL}/api/v1/devices/register`,
    JSON.stringify({ platform: "test", app_version: "k6" }),
    { headers: { "Content-Type": "application/json" } },
  );
  if (registered.status !== 201) {
    throw new Error(`register failed: ${registered.status}`);
  }
  const auth = { Authorization: `Bearer ${registered.json("access_token")}` };
  for (let i = 0; i < 20; i += 1) {
    http.post(`${BASE_URL}/api/v1/checks`, CHECK_BODY, {
      headers: { ...auth, "Content-Type": "application/json" },
    });
  }
  return { headers: auth };
}

export function checkCacheHit(data) {
  const response = http.post(`${BASE_URL}/api/v1/checks`, CHECK_BODY, {
    headers: { ...data.headers, "Content-Type": "application/json" },
    tags: { scenario: "check_cache_hit" },
  });
  check(response, { "check 201": (r) => r.status === 201 });
}

export function evidenceQuery(data) {
  if (!EVIDENCE_ID) {
    throw new Error("EVIDENCE_ID env is required for the 100k evidence scenario");
  }
  const response = http.get(`${BASE_URL}/api/v1/evidence/${EVIDENCE_ID}`, {
    headers: data.headers,
    tags: { scenario: "evidence_query_n100k" },
  });
  check(response, { "evidence 200": (r) => r.status === 200 });
}
