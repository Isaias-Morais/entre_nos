import http from "k6/http";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

const BASE_URL = (__ENV.BASE_URL || "http://127.0.0.1:18000").replace(/\/$/, "");
const SESSION_COOKIE = __ENV.SESSION_COOKIE || "";
const SESSION_ID = __ENV.SESSION_ID || "";

const false429Rate = new Rate("false_429_rate");
const healthzLatency = new Trend("healthz_ms", true);
const readyzLatency = new Trend("readyz_ms", true);
const readLatency = new Trend("read_ms", true);

export const options = {
  scenarios: {
    probes: {
      executor: "constant-vus",
      vus: 1,
      duration: "20s",
      exec: "probeHealth",
    },
    dual_client_polling: {
      executor: "per-vu-iterations",
      vus: 2,
      iterations: 20,
      exec: "pollHomeAndSession",
    },
  },
  thresholds: {
    healthz_ms: ["p(95)<=25"],
    readyz_ms: ["p(95)<=150"],
    read_ms: ["p(95)<=300"],
    false_429_rate: ["rate==0"],
    http_req_failed: ["rate==0"],
  },
};

export function probeHealth() {
  const hz = http.get(`${BASE_URL}/healthz`);
  healthzLatency.add(hz.timings.duration);
  check(hz, { "healthz 200": (r) => r.status === 200 });

  const rz = http.get(`${BASE_URL}/readyz`);
  readyzLatency.add(rz.timings.duration);
  check(rz, { "readyz 200": (r) => r.status === 200 });
  sleep(1);
}

export function pollHomeAndSession() {
  const headers = { Origin: BASE_URL };
  if (SESSION_COOKIE) {
    headers.Cookie = `session_id=${SESSION_COOKIE}`;
  }

  const target = SESSION_ID
    ? `${BASE_URL}/api/v1/reunion-sessions/${SESSION_ID}`
    : `${BASE_URL}/api/v1/home`;

  const res = http.get(target, { headers });
  false429Rate.add(res.status === 429);
  if (SESSION_COOKIE) {
    readLatency.add(res.timings.duration);
    check(res, {
      "poll 200": (r) => r.status === 200,
      "payload <= 20KB": (r) => r.body && r.body.length <= 20 * 1024,
    });
  } else {
    check(res, {
      "unauth 401 JSON": (r) => r.status === 401,
    });
  }
  sleep(2.5);
}
