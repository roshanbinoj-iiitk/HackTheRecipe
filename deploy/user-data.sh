#!/bin/bash
# EC2 user data for the backend host (Ubuntu 22.04 / 24.04): installs Docker
# and the Compose plugin. deploy/deploy.sh then ships and starts the stack.
# Also used unchanged for the Floci-emulated instance, which runs as a plain
# container without systemd, so dockerd is started directly there.
set -euxo pipefail
trap 'touch /var/lib/htr-bootstrap-failed' ERR

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends docker.io docker-compose-v2 ca-certificates curl

if [ -d /run/systemd/system ]; then
  systemctl enable --now docker
  id ubuntu >/dev/null 2>&1 && usermod -aG docker ubuntu
else
  # Docker-in-Docker: overlay on top of the container's overlay root cannot
  # be mounted, so use the vfs driver (slower, more disk, always works).
  mkdir -p /etc/docker
  echo '{"storage-driver": "vfs", "features": {"containerd-snapshotter": false}}' > /etc/docker/daemon.json
  nohup dockerd >/var/log/dockerd.log 2>&1 &
  for _ in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
fi

docker info >/dev/null
docker compose version
mkdir -p /opt/hacktherecipe
touch /var/lib/htr-bootstrap-done
