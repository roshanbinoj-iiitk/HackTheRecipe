#!/usr/bin/env bash
# Full deployment rehearsal against Floci: provision the instance (unless
# it already exists), deploy the committed code with deploy/deploy.sh, and
# smoke-test it through the forwarded HTTPS port.
# ENV_FILE defaults to deploy.env, else deploy.env.example (no Gemini key:
# everything but /api/chat works). CHAT=1 also tests /api/chat.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[ -f deploy/floci/.state/target.env ] || deploy/floci/provision.sh
set -a; source deploy/floci/.state/target.env; set +a
if [ -z "${ENV_FILE:-}" ]; then
  ENV_FILE=deploy.env; [ -f "$ENV_FILE" ] || ENV_FILE=deploy.env.example
fi
# Floci's metadata proxy can hold 0.0.0.0:80 inside the instance, so publish
# on the instance's private IP, which is where Floci forwards ports 80/443.
ENV_FILE="$ENV_FILE" SITE_ADDRESS=localhost BIND_ADDRESS="$PRIVATE_IP" deploy/deploy.sh
INSECURE=1 HTTP_URL="$HTTP_URL" deploy/smoke.sh "$HTTPS_URL"
