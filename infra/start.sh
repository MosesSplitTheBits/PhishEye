#!/bin/bash
# Terraform fills in ${image}, ${db_host} and ${secret_arn}.
set -euo pipefail
export AWS_DEFAULT_REGION=eu-north-1

dnf install -y docker jq
systemctl enable --now docker

# The server's role gives access to both of these. No password is written here
aws ecr get-login-password | docker login --username AWS --password-stdin "$(dirname "${image}")"
DB_PASSWORD=$(aws secretsmanager get-secret-value --secret-id "${secret_arn}" --query SecretString --output text | jq -r .password)
export DB_PASSWORD

docker run -d --name phisheye --restart always -p 8000:8000 \
  -e DB_HOST="${db_host}" -e DB_PASSWORD "${image}"
