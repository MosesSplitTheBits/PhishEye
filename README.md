# PhishEye

PhishEye reads an email file, looks for signs of phishing and lists what it found.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scan.py samples/phishing.txt
python -m pytest
```

To open the website, start the database (Docker must be running), then the site,
and go to http://localhost:8000:

```bash
cp .env.example .env
docker compose up -d
uvicorn phisheye.web:app --reload --env-file .env
```

## Scan history

Each scan is saved in PostgreSQL: the date, sender, subject, score, verdict and findings.
The email's text is not saved. A finding can quote a link or a short phrase from the email.

The website only accepts an email that has a sender (a `From:` line). Anything else gets an error
and is not saved.

If the database is down, scanning still works and only the history is unavailable.

## Deploy to AWS

Two servers in two zones run the container behind a load balancer, and RDS keeps the history.
The servers have no public address. Terraform, the AWS CLI and Docker are needed.

```bash
# 1. The image store, once
terraform -chdir=infra/registry init
terraform -chdir=infra/registry apply

# 2. Build the container and push it
REPO=$(terraform -chdir=infra/registry output -raw repository_url)
aws ecr get-login-password --region eu-north-1 | docker login --username AWS --password-stdin "${REPO%%/*}"
docker build --platform linux/arm64 --provenance=false -t "${REPO}:v1" .
docker push "${REPO}:v1"

# 3. Who may open the site, and who gets the alarms. The file stays out of Git
cat > infra/terraform.tfvars <<EOF
allowed_ips = ["$(curl -s https://checkip.amazonaws.com)/32"]
alert_email = "you@example.com"
EOF

# 4. Everything else. The end prints site_url
terraform -chdir=infra init
terraform -chdir=infra apply
```

A pushed version can't be overwritten. For new code, push `v2` and set `image_tag = "v2"`
in `terraform.tfvars`. `terraform -chdir=infra destroy` deletes everything except the image store,
including the saved history.

## Risk scoring

Each sign adds points, and stronger signs add more.

| Sign | Points |
|---|---|
| Link text hides the real site | 35 |
| Sender imitates a known brand | 35 |
| Dangerous attachment | 35 |
| Link goes to an IP address | 25 |
| Answers go to a private mailbox | 20 |
| Pressure, requests for secrets or promises of money | 15 |
| The mail server has no DMARC pass | 15 |
| Uncommon domain ending | 10 |
| Short link | 10 |

The points are added up. Each sign counts once, and the total stops at 100.

| Score | Verdict |
|---|---|
| 0 to 24 | Low risk |
| 25 to 59 | Suspicious |
| 60 to 100 | Likely phishing |

**Why one weak sign never decides alone:** honest emails can show one too. A newsletter
with an `.xyz` link gets 10 points and stays low risk. An email that hides an IP address
behind a PayPal link gets 35 + 25 = 60, which is likely phishing.

## Known limits

The sender check compares whole words with a short list of brands, so it can be wrong:

- **Joined words get through:** `paypalsecurity.com` is one word, so it doesn't match `paypal`.
- **Misspellings get through:** `paypall.com` isn't caught. Only `1` for `l` and `0` for `o` are.
- **Honest senders can be flagged:** for example, a shop called "Apple Repair Center".
- **Hebrew brand names get through:** only names in English letters are compared.

A DMARC pass proves which domain sent the email, not that the sender is honest. A small business
without DMARC gets 15 points and stays low risk.
