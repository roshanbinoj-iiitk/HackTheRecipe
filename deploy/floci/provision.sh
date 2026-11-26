#!/usr/bin/env bash
# Provision the backend host on Floci with the same AWS calls as on EC2:
#   * an ED25519 key pair,
#   * security group htr-web: SSH (22) from SSH_CIDR only, 80 and 443 from
#     anywhere, and nothing for the API's own port 8000,
#   * an Ubuntu 24.04 instance with deploy/user-data.sh as its user data.
# Floci runs the instance as a Docker container and forwards SSH and the
# opened ports to host ports; this script records them in
# deploy/floci/.state/target.env for deploy.sh and smoke.sh.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
source deploy/floci/env.sh

NAME=hacktherecipe-api
KEY_NAME=htr-deploy
SG_NAME=htr-web
SSH_CIDR="${SSH_CIDR:-127.0.0.1/32}"
INSTANCE_TYPE="${INSTANCE_TYPE:-t3.small}"
case "$(uname -m)" in
  aarch64|arm64) AMI=ami-ubuntu2404-arm64 ;;
  *) AMI=ami-ubuntu2404-amd64 ;;
esac

[ -f "$STATE_DIR/target.env" ] && { echo "Already provisioned ($STATE_DIR/target.env). Run deploy/floci/teardown.sh first." >&2; exit 1; }
mkdir -p "$STATE_DIR"
KEY_FILE="$STATE_DIR/$KEY_NAME.pem"

echo "==> Key pair $KEY_NAME"
(umask 077; aws ec2 create-key-pair --key-name "$KEY_NAME" --key-type ed25519 \
  --query KeyMaterial --output text > "$KEY_FILE")

echo "==> Security group $SG_NAME"
SG_ID="$(aws ec2 create-security-group --group-name "$SG_NAME" \
  --description "HackTheRecipe API: SSH from admin, HTTP/HTTPS from anywhere" \
  --query GroupId --output text)"
aws ec2 authorize-security-group-ingress --group-id "$SG_ID" --ip-permissions \
  "IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=$SSH_CIDR,Description=admin SSH}]" \
  "IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTP to HTTPS redirect}]" \
  "IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0,Description=HTTPS}]" >/dev/null

echo "==> Instance ($AMI, $INSTANCE_TYPE)"
INSTANCE_ID="$(aws ec2 run-instances --image-id "$AMI" --instance-type "$INSTANCE_TYPE" \
  --count 1 --key-name "$KEY_NAME" --security-group-ids "$SG_ID" \
  --user-data file://deploy/user-data.sh \
  --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$NAME}]" \
  --query 'Instances[0].InstanceId' --output text)"
echo "    $INSTANCE_ID"
aws ec2 wait instance-running --instance-ids "$INSTANCE_ID"
read -r PUBLIC_IP PRIVATE_IP < <(aws ec2 describe-instances --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[0].Instances[0].[PublicIpAddress,PrivateIpAddress]' --output text)

# Floci-specific: find the host ports it published for 22, 80 and 443.
host_port() {  # container, container port
  for _ in $(seq 1 150); do
    p="$(docker port "$1" "$2/tcp" 2>/dev/null | head -1 | awk -F: '{print $NF}')"
    [ -n "$p" ] && { echo "$p"; return; }
    sleep 2
  done
  echo "Timed out waiting for Floci to publish $1:$2" >&2; return 1
}
SSH_PORT="$(host_port "floci-aws-ec2-$INSTANCE_ID" 22)"
HTTPS_PORT="$(host_port "floci-aws-ec2-fwd-$INSTANCE_ID-443" 443)"
HTTP_PORT="$(host_port "floci-aws-ec2-fwd-$INSTANCE_ID-80" 80)"

cat > "$STATE_DIR/target.env" <<STATE
INSTANCE_ID=$INSTANCE_ID
SG_ID=$SG_ID
KEY_NAME=$KEY_NAME
SSH_HOST=$PUBLIC_IP
PRIVATE_IP=$PRIVATE_IP
SSH_PORT=$SSH_PORT
SSH_USER=root
SSH_KEY=$KEY_FILE
KNOWN_HOSTS=$STATE_DIR/known_hosts
HTTPS_URL=https://localhost:$HTTPS_PORT
HTTP_URL=http://localhost:$HTTP_PORT
STATE

ssh_opts=(-i "$KEY_FILE" -p "$SSH_PORT" -o BatchMode=yes -o ConnectTimeout=5
          -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile="$STATE_DIR/known_hosts")
echo "==> Waiting for SSH on $PUBLIC_IP:$SSH_PORT"
for _ in $(seq 1 90); do ssh "${ssh_opts[@]}" "root@$PUBLIC_IP" true 2>/dev/null && break; sleep 2; done
ssh "${ssh_opts[@]}" "root@$PUBLIC_IP" true

echo "==> Waiting for user data (Docker install)"
for _ in $(seq 1 150); do
  if ssh "${ssh_opts[@]}" "root@$PUBLIC_IP" test -f /var/lib/htr-bootstrap-failed; then
    echo "User data failed; see 'docker compose -f deploy/floci/compose.yaml logs floci'" >&2; exit 1
  fi
  ssh "${ssh_opts[@]}" "root@$PUBLIC_IP" test -f /var/lib/htr-bootstrap-done && break
  sleep 4
done
ssh "${ssh_opts[@]}" "root@$PUBLIC_IP" "docker --version && docker compose version"
echo "==> Provisioned $INSTANCE_ID: SSH $PUBLIC_IP:$SSH_PORT, HTTPS localhost:$HTTPS_PORT, HTTP localhost:$HTTP_PORT"
