#!/bin/bash
# Terraform fills in ${image}, ${db_host}, ${secret_arn} and ${log_group}.
set -euo pipefail
export AWS_DEFAULT_REGION=eu-north-1

dnf install -y docker jq
systemctl enable --now docker

# The server's role gives access to both of these. No password is written here
aws ecr get-login-password | docker login --username AWS --password-stdin "$(dirname "${image}")"
DB_PASSWORD=$(aws secretsmanager get-secret-value --secret-id "${secret_arn}" --query SecretString --output text | jq -r .password)
export DB_PASSWORD

# Docker sends the logs with the server's role, one log stream per server.
# non-blocking: if the log service is down we lose log lines, but the site keeps working
docker run -d --name phisheye --restart always -p 8000:8000 \
  --log-driver awslogs --log-opt awslogs-group="${log_group}" \
  --log-opt awslogs-stream="$(hostname)" --log-opt mode=non-blocking \
  -e DB_HOST="${db_host}" -e DB_PASSWORD "${image}"
