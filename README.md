# PhishEye

PhishEye reads an email, looks for signs of phishing, and explains every sign it found.
It runs on AWS on two servers behind a load balancer, with a database for the scan history
and a dashboard and alarms that watch it all. Everything on AWS is built with Terraform.

<img src="docs/images/scan_result.png" alt="A scan result: likely phishing, 100 out of 100, with the signs in each category" width="560">

**Contents:** [Architecture](#architecture) · [Run it locally](#run-it-locally) ·
[How the detector works](#how-the-detector-works) · [Decisions](#decisions-and-why) ·
[Monitoring](#monitoring) · [What broke](#what-broke-and-what-i-learned) ·
[Deploy to AWS](#deploy-to-aws) · [Next steps](#next-steps)

## Architecture

![Architecture: a load balancer in two zones, two private servers, a private database, and CloudWatch](docs/images/architecture.png)

What happens when someone scans an email:

1. The browser reaches the **load balancer**, the only part that can be reached from the internet.
2. The load balancer picks one of two healthy **EC2 servers**. Each is in a different zone.
3. The app scans the email and saves the result in **RDS PostgreSQL**. The email's text is not
   saved, but a sign can quote a link or a short phrase from it.
4. The app writes one log line about the scan. **CloudWatch** turns these lines into charts and alarms.

| Where | What |
|---|---|
| `phisheye/` | The app: parser, checks, scoring, website, history |
| `scan.py` | The same scan from the command line |
| `infra/` | Terraform for the network, servers, database, permissions and monitoring |
| `infra/registry/` | Terraform for the image store, kept apart so `destroy` doesn't delete the images |
| `samples/`, `demo/` | Made-up emails, and a script that sends them to the live site |
| `tests/` | Automated tests |

## Run it locally

You need Python 3.11 or newer. The website also needs Docker, for the database.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

python scan.py samples/phishing.txt   # scan one file
python -m pytest                      # run the tests
```

For the website, start the database and then the site, and open http://localhost:8000:

```bash
cp .env.example .env
docker compose up -d
uvicorn phisheye.web:app --reload --env-file .env
```

## How the detector works

Each check looks at one category and asks one question. All of them always run.

| Category | Question | Signs and their points |
|---|---|---|
| Identity | Who sent it? | Imitates a known brand (35), answers go to a private mailbox (20), no DMARC pass (15) |
| Links | Where does it lead? | The text hides the real site (35), IP address (25), uncommon domain ending (10), short link (10) |
| Attachments | What does it carry? | A file that can run code or contain macros (35) |
| Content | What does it say? | Pressure, threats, requests for details, promises of money (15) |

The points are added up. Each sign counts once, and the total stops at 100.
**0 to 24** is low risk, **25 to 59** is suspicious, and **60 or more** is likely phishing.

One weak sign never decides alone, because honest emails can show one too. A newsletter with an
`.xyz` link gets 10 points and stays low risk. An email that hides an IP address behind a PayPal
link gets 35 + 25 = 60.

Every result is saved in the history, here with sample emails:

<img src="docs/images/history.png" alt="The history page with sample emails" width="560">

The signs follow [CISA's advice on phishing](https://www.cisa.gov/secure-our-world/recognize-and-report-phishing)
and [MITRE ATT&CK T1566](https://attack.mitre.org/techniques/T1566/).

### How well does it detect?

I measured it on emails it was not built on.

| Emails | Marked suspicious or higher |
|---|---|
| Real phishing in English | 143 of 429 (33%) |
| The same emails without the mail server's headers | 78 of 429 (18%) |
| Honest personal and mailing list emails | 1 of 1,828 (0.1%) |
| Honest newsletters and other hard cases | 12 of 123 (10%) |

It misses many scams and rarely accuses an honest personal email. I kept the rules few and simple,
so that every point in the score can be explained.

- **Paste the full email source.** Without the headers there is no DMARC result or reply address to check.
- **It misses scams made only of words,** such as a manager asking for gift cards, and most Hebrew scams.
- **It misses some attachments,** such as `.zip` and `.html` files.
- **Brand names are matched as whole words.** `paypa1.com` is caught, but `paypall.com` and
  `paypalsecurity.com` are not. A shop called "Apple Repair Center" is flagged by mistake.
- **About the data:** the phishing emails are a sample of
  [phishing_pot](https://github.com/rf-peixoto/phishing_pot) (2021 to 2026), without gambling spam.
  The honest ones are from the SpamAssassin public corpus (2002), so false alarms on modern emails
  are mostly unmeasured.

## Decisions and why

### Availability and reliability

| I chose | Instead of | Because |
|---|---|---|
| An Auto Scaling Group that keeps two servers | Two fixed servers | A failed server is replaced without me |
| A `/health` check that skips the database | A check that includes it | If the database is down, both servers would look dead and the whole site would go offline |
| Showing the result even when saving fails | Returning an error | The user came for the answer. An alarm tells me that the history is losing scans |
| RDS | A database container on a server | Servers come and go, the data must stay. Backups come with it |
| One NAT gateway and a database in one zone | One in each zone | Cost. If that zone fails, the history is unavailable, and new servers can't start until it is back |

### Permissions and security

| I chose | Instead of | Because |
|---|---|---|
| Servers in private subnets | Servers with public addresses | Nobody can reach them directly from the internet |
| Security groups in a chain: load balancer, servers, database | Opening ports to the whole network | Each part accepts traffic only from the part before it |
| An IAM role with a few narrow permissions | Access keys on the server | There is no key to steal. It reads one secret and writes to one log group |
| A password that AWS creates in Secrets Manager | A password in a file | It never appears in Git or in the Terraform code |
| Session Manager | SSH | No open port and no key files |
| A site open only to chosen IP addresses | Open to everyone | The site has no login, and the history shows senders and subjects |

The site uses HTTP, because a trusted certificate needs a domain name. With a domain I would add
HTTPS on the load balancer.

## Monitoring

The dashboard answers two questions, from top to bottom.

**1. Is the service working?** What users feel comes first, and possible causes come below it.

| Question | Where to look |
|---|---|
| Are requests succeeding? | Errors (5xx), split into load balancer and app |
| How many requests arrive? | Requests |
| Is it slow? | Response time, typical (p50) and slow (p95) |
| Are the servers healthy? | Healthy servers |
| How hard do they work? | CPU per server |
| Is the database fine? | Database CPU and connections, and scans that were not saved |
| What did the app say? | CloudWatch log group `/phisheye/app`, one stream per server |

**2. Do the answers make sense?** A site can be fast and healthy and still give wrong answers.
Four charts show the share of emails in which each category found something. A sudden jump is a
question, not proof of a bug, so it has no alarm. A table below them names the exact checks.
[A test below](#what-broke-and-what-i-learned) shows why these charts are there.

![The service charts during a test with 60 scans a minute: no errors and two healthy servers](docs/images/dashboard_service.png)

Every scan leaves one log line with the names of the checks that fired, and nothing from the email.
Here both servers share the work:

![Log lines from both servers in CloudWatch](docs/images/logs.png)

### Alarms

The name says how urgent it is, and all of them send an email.

| Alarm | When | Why this urgency |
|---|---|---|
| `URGENT-phisheye-errors` | More than 5% of requests fail, 3 minutes in a row, from 20 requests a minute | Users are hurt now |
| `URGENT-phisheye-no-servers` | No healthy server | The site is down |
| `URGENT-phisheye-one-server` | One healthy server for 10 minutes | The replacement failed, and the next failure takes the site down |
| `MORNING-phisheye-failed-saves` | A scan was not saved | Users still get their result |
| `MORNING-phisheye-no-logs` | No log lines arrive | The site works, but I can't see inside it |

At 60 scans a minute, a typical response took about 12 ms, 95% took less than 25 ms, and each
server used less than 3% of its CPU.

## What broke and what I learned

Two tests taught me the most.

**The monitoring went blind.** The servers lost their permission to write logs. The site worked and every
AWS chart looked healthy, but the charts made from logs went empty and no alarm fired. So I added the
no-logs alarm and removed the permission again: [its email](docs/images/alarm_email.png) came about 11
minutes after the last log line.

![The charts that are made from logs, with a gap of more than 20 minutes](docs/images/missing_logs.png)

**The answers became wrong.** I sent the same 13 made-up emails without and then with a stamp from a
company's mail filter. My DMARC check reads only the newest stamp, so every email got 15 extra points, and
3 of the 10 honest ones became suspicious. Nothing failed, and only the identity chart moved. I left this
limit in the code on purpose, and the fix is in [Next steps](#next-steps).

![The identity chart jumps from 0 to 100% at 12:16 while the other three stay the same](docs/images/dashboard_answers.png)

The rest, in short:

| What happened | What I saw | What I did or learned |
|---|---|---|
| **Test:** one server was terminated | 5 failed requests in about 15 seconds | The other server took over, and a new one was launched after about a minute |
| **Test:** the database restarted | Every scan answered 200, but 9 were not saved | Only the "not saved" alarm reports this |
| **Problem:** a new version crashed on every server | The logs showed that the app couldn't read its own files | The image now sets the permissions, and I learned to run it locally before pushing |
| **Problem:** new servers were replaced again and again | They needed 304 seconds to start, but got 180 | They get 300 seconds and full CPU speed, and are ready in about 2 minutes |
| **Problem:** one request got a 502 | Likely the app closed a quiet connection before the load balancer did | The app now waits longer than the load balancer. It happened once, so I can't prove the cause |

## Deploy to AWS

You need Terraform, the AWS CLI (signed in) and Docker. It costs about $3 a day while it runs.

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
image_tag   = "v1"
EOF

# 4. Everything else. The end prints site_url
terraform -chdir=infra init
terraform -chdir=infra apply
```

AWS then sends an email to confirm the alarms. No alarm arrives until you click its link.

To see the dashboard move, send sample emails to the site, one per second:

```bash
bash demo/send_emails.sh samples
```

A pushed version can't be overwritten. For new code, push `v2` and change `image_tag`. The servers
are then replaced one at a time while the site stays up.

When you are done, delete everything except the image store. This also deletes the saved history:

```bash
terraform -chdir=infra destroy
terraform -chdir=infra state list   # prints nothing when all is gone
```

![Terraform destroyed 50 resources, and the list of what is left is empty](docs/images/destroy.png)

## Next steps

- **HTTPS and a login,** so the site could be open to more people.
- **A Gmail add-on,** which needs both of the above first.
- **Password rotation without a restart.** AWS changes the database password every 7 days, but a
  server reads it only when it starts. A long-running server would lose the database until it is replaced.
- **A standby database and a second NAT gateway,** so that losing a zone doesn't hurt.
- **A cache (ElastiCache) if the history page gets busy.** At today's load it would add cost and no speed.
- **A list of trusted mail servers** for the DMARC check, so a mail filter can't hide a real pass. Accepting any
  pass in the email is not enough, because an attacker can write a fake one.

---

I built this with the help of an AI assistant. The design decisions and the failure tests are mine.
