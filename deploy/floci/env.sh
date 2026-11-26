# Sourced by the Floci scripts: point the AWS CLI at the local emulator,
# never at a real AWS account.
export AWS_ENDPOINT_URL="${FLOCI_ENDPOINT:-http://localhost:4566}"
export AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}" AWS_PAGER=""
unset AWS_PROFILE AWS_SESSION_TOKEN
if [[ ! "$AWS_ENDPOINT_URL" =~ ^http://(localhost|127\.0\.0\.1)(:[0-9]+)?$ ]]; then
  echo "Refusing to run: $AWS_ENDPOINT_URL is not a local Floci endpoint" >&2
  exit 1
fi
curl -fsS --max-time 3 "$AWS_ENDPOINT_URL/_floci/health" >/dev/null || {
  echo "Floci is not running at $AWS_ENDPOINT_URL (docker compose -f deploy/floci/compose.yaml up -d)" >&2
  exit 1
}
STATE_DIR=deploy/floci/.state
