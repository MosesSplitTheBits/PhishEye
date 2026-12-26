#!/bin/bash
# Sends the emails in a folder to the live site, one per second. Ctrl+C stops it.
# Usage: bash demo/send_emails.sh samples

folder=${1:-samples}
infra="$(dirname "$0")/../infra"

# Every apply creates a new address, so ask Terraform. SITE=http://... overrides it
site=${SITE:-$(terraform -chdir="$infra" output -raw site_url)} || exit 1

# Real emails never leave this computer
case "$(cd "$folder" && pwd -P)" in
  "" | *real_emails*) echo "Choose a folder with made-up emails."; exit 1 ;;
esac

send() {
  status=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 -F "file=@$1" "$site/scan")
  echo "$(date +%T)  $status  $(basename "$1")" # 200 = scanned, 000 = no answer
}

while true; do
  for email in "$folder"/*.txt; do
    send "$email" & # & = don't wait, so a slow site still gets one email per second
    sleep 1
  done
done
