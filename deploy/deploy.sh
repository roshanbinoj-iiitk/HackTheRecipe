#!/usr/bin/env bash
# Deploy the backend stack (compose.yaml: API + Redis + Caddy) to a Linux
# server over SSH. Works for a real EC2 instance and for the Floci-emulated
# one (deploy/floci/provision.sh writes its connection settings).
#
# Ships the committed tree at GIT_REF with `git archive`, so uncommitted and
# git-ignored files (local .env files, venv, node_modules) never leave this
# machine, plus ENV_FILE as the server's deploy.env. Each deploy goes to
# releases/<commit> and `current` is switched to it, then
# `docker compose up -d --build` replaces the running containers.
# The server needs Docker and the Compose plugin (deploy/user-data.sh).
#
# Required: SSH_HOST, SSH_KEY
# Optional: SSH_PORT (22), SSH_USER (ubuntu), ENV_FILE (deploy.env),
#           SITE_ADDRESS (localhost; the public domain in production),
#           GIT_REF (HEAD), REMOTE_DIR (/opt/hacktherecipe),
#           KNOWN_HOSTS (~/.ssh/known_hosts),
#           BIND_ADDRESS (0.0.0.0; host address Caddy publishes 80/443 on)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

: "${SSH_HOST:?set SSH_HOST}" "${SSH_KEY:?set SSH_KEY}"
SSH_PORT="${SSH_PORT:-22}"
SSH_USER="${SSH_USER:-ubuntu}"
ENV_FILE="${ENV_FILE:-deploy.env}"
SITE_ADDRESS="${SITE_ADDRESS:-localhost}"
GIT_REF="${GIT_REF:-HEAD}"
REMOTE_DIR="${REMOTE_DIR:-/opt/hacktherecipe}"
KNOWN_HOSTS="${KNOWN_HOSTS:-$HOME/.ssh/known_hosts}"
BIND_ADDRESS="${BIND_ADDRESS:-0.0.0.0}"

[ -f "$ENV_FILE" ] || { echo "Missing $ENV_FILE (copy deploy.env.example and fill it in)" >&2; exit 1; }
# These values are interpolated into remote shell commands.
[[ "$SITE_ADDRESS" =~ ^[A-Za-z0-9.-]+$ ]] || { echo "Bad SITE_ADDRESS: $SITE_ADDRESS" >&2; exit 1; }
[[ "$BIND_ADDRESS" =~ ^[0-9.]+$ ]] || { echo "Bad BIND_ADDRESS: $BIND_ADDRESS" >&2; exit 1; }
[[ "$REMOTE_DIR" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "Bad REMOTE_DIR: $REMOTE_DIR" >&2; exit 1; }

REV="$(git rev-parse --short "$GIT_REF")"
RELEASE="$REMOTE_DIR/releases/$REV"
SUDO=""
[ "$SSH_USER" = root ] || SUDO="sudo"
ssh_opts=(-i "$SSH_KEY" -p "$SSH_PORT" -o BatchMode=yes -o ConnectTimeout=10
          -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$KNOWN_HOSTS")
remote() { ssh "${ssh_opts[@]}" "$SSH_USER@$SSH_HOST" "$@"; }

echo "==> Uploading $REV to $SSH_USER@$SSH_HOST:$RELEASE"
git archive --format=tar "$GIT_REF" | remote "$SUDO mkdir -p $RELEASE && $SUDO tar -xf - -C $RELEASE"

echo "==> Uploading $ENV_FILE as $REMOTE_DIR/deploy.env (mode 600)"
remote "umask 077 && $SUDO tee $REMOTE_DIR/deploy.env >/dev/null" < "$ENV_FILE"

echo "==> Building and starting the stack (SITE_ADDRESS=$SITE_ADDRESS)"
start=$(date +%s)
remote "set -e
  $SUDO ln -sfn $REMOTE_DIR/deploy.env $RELEASE/deploy.env
  $SUDO ln -sfn $RELEASE $REMOTE_DIR/current
  cd $REMOTE_DIR/current
  $SUDO env SITE_ADDRESS=$SITE_ADDRESS BIND_ADDRESS=$BIND_ADDRESS docker compose up -d --build --remove-orphans --wait --wait-timeout 180
  $SUDO docker compose ps --format '{{.Service}}: {{.Status}}'"
echo "==> Deployed $REV in $(( $(date +%s) - start ))s"
