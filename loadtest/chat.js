// k6 load test for POST /api/chat on cache hits (the app's main request:
// Redis lookup + product matching for every ingredient + JSON response).
//
// setup() warms the cache with DISHES first (one Gemini call per dish not
// yet cached), so the measured phase never calls Gemini.
// The chat rate limit (CHAT_RATE_LIMIT, default 10/min per IP) must be
// raised for the test: every k6 request comes from one IP.
//
//   docker run --rm --network host -v "$PWD/loadtest:/scripts" \
//     -e BASE_URL=https://localhost -e VUS=20 grafana/k6:2.4.0 run /scripts/chat.js
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'https://localhost';
const VUS = Number(__ENV.VUS || 20);
const HOLD = __ENV.HOLD || '2m';
const DISHES = ['dal tadka', 'paneer butter masala', 'chana masala', 'veg biryani',
                'aloo gobi', 'palak paneer', 'rajma', 'masala dosa', 'poha', 'upma'];
const params = { headers: { 'Content-Type': 'application/json' }, timeout: '60s' };

export const options = {
  insecureSkipTLSVerify: true,  // Caddy's local CA on localhost
  setupTimeout: '10m',          // warm-up waits on Gemini
  stages: [
    { duration: '30s', target: VUS },
    { duration: HOLD, target: VUS },
    { duration: '15s', target: 0 },
  ],
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
};

export function setup() {
  for (const dish of DISHES) {
    let r;
    for (let attempt = 1; attempt <= 3; attempt++) {
      r = http.post(`${BASE}/api/chat`, JSON.stringify({ message: dish }), params);
      if (r.status === 200) break;
      sleep(10);  // Gemini free tier: transient 502s and 15 requests/minute
    }
    if (r.status !== 200) throw new Error(`warm-up failed for "${dish}": ${r.status}`);
    // A slow answer was a cache miss (a Gemini call): pace the next one.
    if (r.timings.duration > 1000) sleep(4.5);
  }
}

export default function () {
  const dish = DISHES[Math.floor(Math.random() * DISHES.length)];
  const r = http.post(`${BASE}/api/chat`, JSON.stringify({ message: dish }), params);
  check(r, {
    'status 200': (res) => res.status === 200,
    'has ingredients': (res) => res.status === 200 && res.json('ingredients').length > 0,
  });
}
