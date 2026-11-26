#!/usr/bin/env bash
# Smoke-test a deployed backend through its public URL (Caddy, HTTPS).
#   deploy/smoke.sh https://api.example.com
# INSECURE=1  accept Caddy's internal CA (localhost / Floci runs)
# HTTP_URL    plain-HTTP URL; checks it redirects to HTTPS
# ORIGIN      frontend origin to check CORS for (default: the Vercel app)
# CHAT=1      also POST a real dish to /api/chat twice (calls Gemini once)
set -euo pipefail
BASE="${1:?usage: smoke.sh BASE_URL}"
BASE="${BASE%/}"
ORIGIN="${ORIGIN:-https://hack-the-recipe.vercel.app}"
curl_opts=(-sS --max-time 30)
[ "${INSECURE:-0}" = 1 ] && curl_opts+=(-k)

pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*" >&2; exit 1; }
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

health="$(curl "${curl_opts[@]}" "$BASE/api/health")" || fail "GET /api/health"
[ "$(json 'd["status"]' <<<"$health")" = ok ] || fail "health: $health"
[ "$(json 'd["redis"]' <<<"$health")" = ok ] || fail "Redis not reachable from the API: $health"
pass "GET /api/health -> $health"

total="$(curl "${curl_opts[@]}" "$BASE/api/products?page_size=1" | json 'd["total"]')"
[ "$total" -gt 27000 ] || fail "catalogue has $total products"
pass "GET /api/products -> $total products"

code="$(curl "${curl_opts[@]}" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
  -d '{"message":""}' "$BASE/api/chat")"
[ "$code" = 422 ] || fail "empty chat message returned $code, expected 422"
pass "POST /api/chat with an empty message -> 422"

allowed="$(curl "${curl_opts[@]}" -o /dev/null -D - -X OPTIONS -H "Origin: $ORIGIN" \
  -H 'Access-Control-Request-Method: POST' "$BASE/api/chat" | tr -d '\r' \
  | awk -F': ' 'tolower($1)=="access-control-allow-origin"{print $2}')"
[ "$allowed" = "$ORIGIN" ] || fail "CORS preflight from $ORIGIN not allowed (got '$allowed')"
pass "CORS preflight from $ORIGIN allowed"

if [ -n "${HTTP_URL:-}" ]; then
  code="$(curl -sS --max-time 15 -o /dev/null -w '%{http_code}' "${HTTP_URL%/}/api/health")"
  [ "$code" = 308 ] || [ "$code" = 301 ] || fail "HTTP returned $code, expected a redirect to HTTPS"
  pass "HTTP -> $code redirect to HTTPS"
fi

if [ "${CHAT:-0}" = 1 ]; then
  for pass_no in 1 2; do
    out="$(curl "${curl_opts[@]}" -w '\n%{http_code} %{time_total}' -H 'Content-Type: application/json' \
      -d '{"message":"dal tadka"}' "$BASE/api/chat")"
    status="$(tail -1 <<<"$out")"
    [ "${status%% *}" = 200 ] || fail "chat pass $pass_no: $status"
    n="$(head -n -1 <<<"$out" | json 'len(d["ingredients"])')"
    pass "POST /api/chat 'dal tadka' pass $pass_no -> 200, $n ingredients, ${status#* }s"
  done
fi
echo "All smoke checks passed for $BASE"
