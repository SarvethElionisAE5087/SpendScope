<#
.SYNOPSIS
    Deploy a new version of the SpendScope API to Azure Container Apps (T-404).

.DESCRIPTION
    Runs the steps of docs/DEPLOYMENT.md section 4 in the only safe order:
      1. Build the image from backend/ in Azure Container Registry (no local Docker).
      2. Run the database migrations (job spendscope-migrate) and wait for them to succeed.
      3. Point the nightly purge job at the new image.
      4. Only then switch the API to the new image.
    If the migrations fail, the script stops and the API keeps running the previous version.

    It never handles secrets: DATABASE_URL and JWT_SECRET stay in the Container Apps secrets
    created once in docs/DEPLOYMENT.md section 3. Run `az login` first.

.EXAMPLE
    .\scripts\Deploy-Api.ps1 -Registry spendscopeacr
    Deploys the backend/ folder of the current commit, tagged with its short commit hash.
#>
[CmdletBinding()]
param(
    # Azure Container Registry name (without .azurecr.io).
    [Parameter(Mandatory = $true)]
    [string] $Registry,

    [string] $ResourceGroup = 'spendscope-rg',

    # Image tag. Defaults to the current commit, so you can always tell what is deployed.
    [string] $Tag,

    # How long to wait for the migrations before giving up.
    [int] $MigrationTimeoutMinutes = 15
)

$repoRoot = Split-Path -Parent $PSScriptRoot

function Invoke-AzCli {
    # Run az and stop on failure; Windows PowerShell does not stop on a native command's exit code.
    & az @args
    if ($LASTEXITCODE -ne 0) { throw "az $($args -join ' ') failed (exit code $LASTEXITCODE)." }
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    throw 'The Azure CLI (az) is not installed. See docs/DEPLOYMENT.md.'
}
# Checked before 'Stop' below: Windows PowerShell turns redirected stderr into a terminating error.
& az account show --output none 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Not signed in to Azure. Run "az login" first.' }

$ErrorActionPreference = 'Stop'

# az acr build uploads the backend folder as it is on disk, so deploy committed code only.
$changes = git -C $repoRoot status --porcelain -- backend
if ($changes) {
    throw "backend/ has uncommitted changes. Commit them first so the deployed version is known:`n$($changes -join "`n")"
}
if (-not $Tag) { $Tag = (git -C $repoRoot rev-parse --short HEAD).Trim() }

$image = "$Registry.azurecr.io/spendscope-api:$Tag"
Write-Host "Deploying $image to resource group $ResourceGroup"

Write-Host '1/4 Building the image in Azure Container Registry...'
Invoke-AzCli acr build --registry $Registry --image "spendscope-api:$Tag" (Join-Path $repoRoot 'backend')

Write-Host '2/4 Running the database migrations (alembic upgrade head)...'
Invoke-AzCli containerapp job update --name spendscope-migrate --resource-group $ResourceGroup --image $image --output none
$execution = "$(Invoke-AzCli containerapp job start --name spendscope-migrate --resource-group $ResourceGroup --query name --output tsv)".Trim()
if (-not $execution) {
    throw 'The migration job started, but az returned no execution name. Check spendscope-migrate > Execution history in the Azure portal before deploying again.'
}
$deadline = (Get-Date).AddMinutes($MigrationTimeoutMinutes)
do {
    Start-Sleep -Seconds 10
    $status = "$(Invoke-AzCli containerapp job execution show --name spendscope-migrate --resource-group $ResourceGroup `
        --job-execution-name $execution --query properties.status --output tsv)".Trim()
    Write-Host "    migration $execution`: $status"
    if ($status -in 'Failed', 'Stopped', 'Degraded') {
        throw "The migrations did not succeed ($status). The API still runs the previous version. Read the job's logs in the Azure portal (spendscope-migrate > Execution history)."
    }
    if ((Get-Date) -gt $deadline) {
        throw "The migrations were still '$status' after $MigrationTimeoutMinutes minutes. The API still runs the previous version."
    }
} while ($status -ne 'Succeeded')

Write-Host '3/4 Updating the nightly purge job...'
Invoke-AzCli containerapp job update --name spendscope-purge --resource-group $ResourceGroup --image $image --output none

Write-Host '4/4 Switching the API to the new image...'
Invoke-AzCli containerapp update --name spendscope-api --resource-group $ResourceGroup --image $image --output none

$fqdn = "$(Invoke-AzCli containerapp show --name spendscope-api --resource-group $ResourceGroup `
    --query properties.configuration.ingress.fqdn --output tsv)".Trim()
Write-Host "Done. Check it: https://$fqdn/api/v1/health/ready should return 200 (the first request after idle can take a few seconds)."
