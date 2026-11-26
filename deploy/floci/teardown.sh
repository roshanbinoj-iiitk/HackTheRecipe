#!/usr/bin/env bash
# Terminate the Floci instance and delete its security group and key pair.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
source deploy/floci/env.sh
[ -f "$STATE_DIR/target.env" ] || { echo "Nothing to tear down ($STATE_DIR/target.env missing)"; exit 0; }
source "$STATE_DIR/target.env"

echo "==> Terminating $INSTANCE_ID"
aws ec2 terminate-instances --instance-ids "$INSTANCE_ID" >/dev/null
aws ec2 wait instance-terminated --instance-ids "$INSTANCE_ID"
echo "==> Deleting security group $SG_ID and key pair $KEY_NAME"
aws ec2 delete-security-group --group-id "$SG_ID"
aws ec2 delete-key-pair --key-name "$KEY_NAME" >/dev/null
rm -f "$STATE_DIR/target.env" "$STATE_DIR/known_hosts" "$SSH_KEY"
echo "==> Done"
