# SpendScope deployment (T-404)

Decision D-12 (2026-12-06):
- **Now:** Azure for Students in the **Central India** region (Pune) for the first live deployment and closed testing.
- **Later:** DigitalOcean Bangalore (BLR1) is the paid path once SpendScope opens to external users (§8).

The commands below use the Azure CLI (`az`) from PowerShell, run from the repository root. Check them against the current Azure documentation before running: options change. Docker is not needed on your computer, because Azure builds the image.

## 1. What runs where

| Part | Azure service | Settings |
|---|---|---|
| API | Container App `spendscope-api` | Image built from `backend/Dockerfile`; external HTTPS ingress on port 8000; min 0, max **1** replica (the rate limits are in memory); 0.25 vCPU / 0.5 GiB |
| Database | Azure Database for PostgreSQL – Flexible Server | **PostgreSQL 18** (same as development); Burstable **B1ms**; 32 GiB; TLS required; **backup retention 35 days** (§5) |
| Migrations | Container Apps job `spendscope-migrate` (manual trigger) | `alembic upgrade head`. `scripts/Deploy-Api.ps1` runs it and waits for success before the API moves to a new version (§4) |
| Nightly purge | Container Apps job `spendscope-purge` (schedule) | `python app/jobs/purge.py` at 02:00 IST (`30 20 * * *` in UTC) |
| Images | Azure Container Registry (Basic) | `az acr build` builds in Azure. The API and the jobs pull with their own managed identity, so there is no registry password |
| Logs | Log Analytics workspace | **90-day retention** (Privacy Notice §6); the app never logs request bodies or secrets (§6) |

Costs: the Container Apps free monthly grant covers a small API and two short jobs. The database (B1ms), the registry (Basic) and log retention beyond 31 days use the $100 student credit. Check the Azure pricing calculator for Central India before creating anything, and set a budget alert.

## 2. Secrets and settings

These are set as Container Apps **secrets**, never in the repository or the image.

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `production`. The app then refuses a weak `JWT_SECRET` and an unencrypted database connection, and turns off the API docs pages |
| `DATABASE_URL` | `postgresql+psycopg://spendscope_admin:<password>@<server>.postgres.database.azure.com:5432/spendscope?sslmode=require` (secret) |
| `JWT_SECRET` | 64 random bytes (secret) |
| `TRUSTED_PROXY_HOPS` | `1`: Container Apps ingress is the one proxy, so the rate limits see the real client address |
| `LOG_LEVEL` | `INFO` |

How to handle them:
- §3 generates the database password and `JWT_SECRET` into PowerShell variables. They never appear on screen, in your command history or in a file. Both use only URL-safe characters (letters, digits, `-` and `_`), so the password needs no encoding inside `DATABASE_URL`.
- Save the database password in a password manager: you need it again for exports (§5).
- `JWT_SECRET` needs no copy. If it is lost, set a new one; the only effect is that everyone is signed out.
- Rotating `JWT_SECRET` signs everyone out: access tokens stop verifying, and the apps refresh or ask users to sign in again.

## 3. First deployment

Names and secrets first. The server and registry names must be unique across Azure.

```powershell
az login
$rg = "spendscope-rg"; $loc = "centralindia"
$server = "<server>"        # for example spendscope-db-<your initials>
$registry = "<registry>"    # letters and digits only, for example spendscopeacr<initials>
az group create --name $rg --location $loc

# Secrets go into variables only. Azure wants upper case, lower case and digits in the password.
$py = "backend\.venv\Scripts\python"
do { $dbPassword = & $py -c "import secrets; print(secrets.token_urlsafe(32))" }
until ($dbPassword -cmatch '[A-Z]' -and $dbPassword -cmatch '[a-z]' -and $dbPassword -match '[0-9]')
$jwtSecret = & $py -c "import secrets; print(secrets.token_urlsafe(64))"
$dbPassword | Set-Clipboard   # paste it into your password manager now, then copy something else
```

Database (PostgreSQL 18, B1ms, 35-day backups) and the logs. `--public-access 0.0.0.0` lets only Azure services connect. TLS and the strong password protect the connection (a private network costs more).

```powershell
az postgres flexible-server create --resource-group $rg --name $server --location $loc `
  --version 18 --tier Burstable --sku-name Standard_B1ms --storage-size 32 `
  --backup-retention 35 --admin-user spendscope_admin --admin-password $dbPassword `
  --public-access 0.0.0.0
az postgres flexible-server db create --resource-group $rg --server-name $server --database-name spendscope
$databaseUrl = "postgresql+psycopg://spendscope_admin:$dbPassword@$server.postgres.database.azure.com:5432/spendscope?sslmode=require"

# Logs kept 90 days, and the Container Apps environment that sends its logs there.
az monitor log-analytics workspace create --resource-group $rg --workspace-name spendscope-logs `
  --location $loc --retention-time 90
$ws = az monitor log-analytics workspace show -g $rg -n spendscope-logs --query customerId -o tsv
$wsKey = az monitor log-analytics workspace get-shared-keys -g $rg -n spendscope-logs --query primarySharedKey -o tsv
az containerapp env create --resource-group $rg --name spendscope-env --location $loc `
  --logs-workspace-id $ws --logs-workspace-key $wsKey

# Build the image in Azure (no local Docker), tagged with the commit it came from.
az acr create --resource-group $rg --name $registry --sku Basic
$tag = git rev-parse --short HEAD
az acr build --registry $registry --image "spendscope-api:$tag" backend
```

Create the migration job and run it, then the API, then the nightly purge job, all with the same image, secrets and variables. `--registry-identity system` gives each one a managed identity, and `az` grants that identity the AcrPull role on the registry so it can pull the image. If a first start reports that the image cannot be pulled, check the registry → Access control (IAM) for those role assignments.

```powershell
$image = "$registry.azurecr.io/spendscope-api:$tag"
$secrets = "database-url=$databaseUrl", "jwt-secret=$jwtSecret"
$vars = "ENVIRONMENT=production", "DATABASE_URL=secretref:database-url", `
        "JWT_SECRET=secretref:jwt-secret", "TRUSTED_PROXY_HOPS=1", "LOG_LEVEL=INFO"

az containerapp job create --resource-group $rg --name spendscope-migrate --environment spendscope-env `
  --trigger-type Manual --replica-timeout 600 --replica-retry-limit 0 `
  --image $image --registry-server "$registry.azurecr.io" --registry-identity system --mi-system-assigned `
  --secrets $secrets --env-vars $vars --command "alembic" --args "upgrade" "head"
az containerapp job start --resource-group $rg --name spendscope-migrate
# Repeat until the execution's status is Succeeded:
az containerapp job execution list --resource-group $rg --name spendscope-migrate `
  --query "[].{name:name, status:properties.status}" -o table

az containerapp create --resource-group $rg --name spendscope-api --environment spendscope-env `
  --image $image --registry-server "$registry.azurecr.io" --registry-identity system --system-assigned `
  --target-port 8000 --ingress external `
  --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi --secrets $secrets --env-vars $vars

az containerapp job create --resource-group $rg --name spendscope-purge --environment spendscope-env `
  --trigger-type Schedule --cron-expression "30 20 * * *" --replica-timeout 1800 --replica-retry-limit 1 `
  --image $image --registry-server "$registry.azurecr.io" --registry-identity system --mi-system-assigned `
  --secrets $secrets --env-vars $vars --command "python" --args "app/jobs/purge.py"
```

The purge job runs `python app/jobs/purge.py`, not `python -m app.jobs.purge`. The Azure CLI cannot pass a job an argument that starts with a dash, such as `-m`.

Then close the PowerShell window, so the secret variables are gone.

Check it:
- `https://<api fqdn>/health` and `https://<api fqdn>/api/v1/health/ready` return `200`. Get the address with `az containerapp show -g $rg -n spendscope-api --query properties.configuration.ingress.fqdn -o tsv`. The first request after an idle period can take a few seconds, because the API scales to zero.
- Container Apps serves HTTPS with a managed certificate and does not accept plain HTTP (`--allow-insecure` is off).
- The next morning, the purge job has a Succeeded execution (§6).

Then build the apps against it:
- Android: `flutter build appbundle --release --dart-define=API_BASE_URL=https://<api fqdn>`
- Windows: `dart run msix:create ... --windows-build-args "--dart-define=API_BASE_URL=https://<api fqdn>"`

## 4. Each new version

Commit the backend changes, sign in with `az login`, then run:

```powershell
.\scripts\Deploy-Api.ps1 -Registry "<registry>"
```

The script refuses to run if `backend/` has uncommitted changes, and tags the image with the current commit, so you always know what is deployed. It then:

1. Builds the image in Azure Container Registry.
2. Points `spendscope-migrate` at the new image, runs it and waits for **Succeeded**. If the migrations fail or time out, it stops there, and the API keeps serving the previous version.
3. Points `spendscope-purge` at the new image.
4. Switches `spendscope-api` to the new image.

While step 2 runs, the previous API version is still serving. So write each migration to work with the previous API version too: add columns and tables first, and remove old ones in a later version.

## 5. Backups and restore

**Automatic backups.** Flexible Server makes them itself (daily snapshots plus the transaction log) and keeps them **35 days**. You can restore the database as it was at any moment in those 35 days. This matches Privacy Notice §6: deleted data disappears from the backups within 35 days.

**Test a restore** before external users sign up, then about once a quarter. A restore always creates a new server and never overwrites the original:

```powershell
$rg = "spendscope-rg"; $server = "<server>"
# Restore time in UTC, for example 10 minutes ago.
$when = (Get-Date).ToUniversalTime().AddMinutes(-10).ToString("yyyy-MM-ddTHH:mm:ssZ")
az postgres flexible-server restore --resource-group $rg --name "$server-restore" `
  --source-server $server --restore-time $when
```

Compare a few row counts with the original (for example `users` and `transactions`). Then **delete the restored server**: it is a full copy of everyone's data and costs as much as the original.

```powershell
az postgres flexible-server delete --resource-group $rg --name "$server-restore" --yes
```

**Your own export (optional).** This is for a copy outside Azure, for example before the student credit runs out or before moving to DigitalOcean. Your local PostgreSQL 18 tools match the server. Allow your computer's address only while you export:

```powershell
$myIp = (Invoke-RestMethod https://api.ipify.org)
az postgres flexible-server firewall-rule create --resource-group $rg --server-name $server `
  --name export-pc --start-ip-address $myIp --end-ip-address $myIp
pg_dump --format=custom --file spendscope.dump `
  "host=$server.postgres.database.azure.com dbname=spendscope user=spendscope_admin sslmode=require"
az postgres flexible-server firewall-rule delete --resource-group $rg --server-name $server --name export-pc --yes
```

`pg_dump` asks for the password from your password manager. The dump holds every user's personal financial data:
- Never put it in the repository or in OneDrive.
- Keep it on an encrypted drive.
- Delete it within 35 days, or the backup promise in Privacy Notice §6 no longer holds.

## 6. Logs

The API and both jobs write JSON lines to standard output. Container Apps sends them to the `spendscope-logs` workspace, which keeps them **90 days** (Privacy Notice §6: technical records). What gets logged:
- One record per request: method, path, status and duration, plus a request ID that also appears in error responses.
- Security events with the account ID only.
- From the purge job: one "Account purged" record per account, then a summary line.
- Never request bodies, passwords, tokens, emails, amounts or notes. The log formatter also masks any email address or bearer token that slips into a message (docs/SECURITY.md §9).

To read them: Azure portal → `spendscope-logs` → Logs, for example:

```kusto
ContainerAppConsoleLogs_CL
| where Log_s has "Purged"
| project TimeGenerated, Log_s
| order by TimeGenerated desc
```

A job's executions and their logs are also under the job → Execution history.

## 7. Before external users

These are required before anyone outside the team signs up:
- [ ] Privacy Notice §4–§6 describe this setup (done on this branch). Publish only when the deployment matches.
- [ ] Budget alert on the subscription. If the student credit runs out, Azure switches the subscription off: keep exports (§5).
- [ ] A restore test passed, and the restored server was deleted (§5).
- [ ] `spendscope-purge` succeeded on a scheduled run, with its summary line in the logs (§6).
- [ ] A database login for the API that owns only the `spendscope` database, instead of the server admin `spendscope_admin`. A leaked `DATABASE_URL` then exposes one database, not the whole server.
- [ ] Email verification and password reset (T-505, D-21) before public release.

Before turning on the AI assistant (M5B, D-10). Development and tests use Gemini's **free tier**, with invented data only; real users get the **paid tier**. The app enforces the line: in production it refuses to start with prices of 0, or with the free-tier AI consent text.

| | Development and tests | Production (real users) |
|---|---|---|
| Gemini tier | Free: prices `0` | Paid: Cloud Billing on the API key's project; prices above 0 |
| Data sent to Google | Invented test data only: Google's free-tier terms forbid personal information | Real users' minimised data, as Privacy Notice §3 lists |
| AI consent text | Version `2026-12-13`, which describes the free tier | A new version that describes the paid plan, as Privacy Notice §3 does |
| Enforced by | — | `app/core/config.py` (prices) and `check_ai_consent_for_production` in `app/core/legal.py`; tested in `tests/test_config.py` and `tests/test_legal_documents.py` |

- [x] Privacy Notice and Terms version `2026-12-13` name Google's Gemini API, what it receives and that assistant data may be processed outside India (M5B step 6). Existing accounts accept it in the app.
- [ ] The **paid tier** of the Gemini API (Cloud Billing on the API key's project). Never the free tier: Google's terms forbid personal information on it, and there it may use prompts to improve its products.
- [ ] A **new AI consent text and version** on both sides (`ai_consent_text.dart` and `CURRENT_AI_CONSENT_VERSION`) that describes the paid plan as Privacy Notice §3 does: no use to improve Google's products, 55 days for misuse checks, processing outside India. Keep `2026-12-13` in `FREE_TIER_AI_CONSENT_VERSIONS`, so the free-tier text can never come back in production. `test_the_current_ai_consent_text_describes_the_free_tier` then fails on purpose: replace it with a test of the new text.
- [ ] Set `AI_PROVIDER=gemini`, `AI_MODEL` and the paid prices `AI_INPUT_USD_PER_MTOK` / `AI_OUTPUT_USD_PER_MTOK` (0.30 / 2.50 for `gemini-3.5-flash-lite` on 2026-12-13), and store `AI_API_KEY` as a Container Apps secret (`secretref:ai-api-key`). The app refuses the free tier's prices of 0 in production.
- [ ] A budget alert on the Google Cloud billing account, in addition to the US$2 daily cap the app enforces (D-29).

Before deploying receipt scanning (M5A), because a container's own disk is lost on every restart and scale to zero:
- [ ] Mount an Azure Files share into `spendscope-api` **and** `spendscope-purge` (the purge deletes images too), and set `FILE_STORE_DIR` to the mount path in both. Locally the images are in `backend/var/files` (git-ignored).
- [ ] If the share keeps deleted files (soft delete) or snapshots, keep them at most 35 days, as Privacy Notice §6 promises for backups.
- [ ] The image installs Tesseract from Debian (`backend/Dockerfile`, added with T-509; not yet built, because Docker is not installed on the development PC). After the first `az acr build`, check that a receipt upload reaches `processed`. Check that 0.5 GiB of memory is enough for OCR on a real receipt, otherwise give the API 1 GiB. Leave `TESSERACT_CMD` unset: `tesseract` is on the image's PATH.

## 8. Paid production path: DigitalOcean Bangalore (BLR1)

When SpendScope opens to external users and needs a plan that does not expire with student credit, move to DigitalOcean in Bangalore:
- **API and jobs:** the same `backend/Dockerfile`, on App Platform if it is offered in BLR1, otherwise on a small Droplet with a managed load balancer or Caddy for HTTPS. One instance until the rate limits move to a shared store. Set `TRUSTED_PROXY_HOPS` to the number of proxies in front of the API.
- **Database:** Managed PostgreSQL in BLR1 with daily backups and point-in-time recovery. Restore an Azure export (§5) into it with `pg_restore`.
- **Migrations:** run `alembic upgrade head` from the new image before switching the API, as in §4.
- **Nightly purge:** an App Platform job or a scheduled task running `python app/jobs/purge.py` (or `python -m app.jobs.purge`).
- **Privacy Notice:** update §4–§6 (provider, region, backup period) and ask users to accept the new version, because the service provider changes.
