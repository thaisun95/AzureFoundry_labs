<#
Lab 2 · Corrigé · Étape 1 : les ressources Azure de Foundry IQ (équivalent des clics du lab officiel).

Crée :
  - un service Azure AI Search (Free) avec l'authentification « Both » (Entra ID + clé)
    -> c'est l'étape « API Access control : Both » que tout le monde oublie dans le lab officiel ;
  - un compte de stockage avec le conteneur contosoproducts et les trois PDF Contoso ;
  - les rôles nécessaires (moindre privilège).

Puis écrit SEARCH_SERVICE_NAME et STORAGE_ACCOUNT_NAME dans .env (racine du dépôt).

Usage (PowerShell, depuis le dossier corrections, après az login) :
    .\lab-02-foundry-iq\solution\bonus_01_creer_ressources.ps1
    .\lab-02-foundry-iq\solution\bonus_01_creer_ressources.ps1 -Suffixe abc12   # noms imposés
#>
param(
    [string]$Suffixe = ""
)
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true

# --- Paramètres lus dans .env (racine du dépôt) ----------------------------------------------------
$racine = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$fichierEnv = Join-Path $racine ".env"
$env_ = @{}
Get-Content $fichierEnv | Where-Object { $_ -match '^\s*([A-Z_]+)=(.*)$' } | ForEach-Object {
    $env_[$Matches[1]] = $Matches[2].Trim()
}
$RG = $env_["AZURE_RESOURCE_GROUP"]
$LOC = $env_["AZURE_LOCATION"]
$FOUNDRY = $env_["FOUNDRY_ACCOUNT_NAME"]
$PROJET = $env_["FOUNDRY_PROJECT_NAME"]

if (-not $Suffixe) {
    # Réutilise les noms déjà écrits dans .env si le script a déjà tourné
    if ($env_["SEARCH_SERVICE_NAME"]) { $Suffixe = $env_["SEARCH_SERVICE_NAME"] -replace '^srch-lab-foundry-', '' }
    else { $Suffixe = -join ((97..122) + (48..57) | Get-Random -Count 5 | ForEach-Object { [char]$_ }) }
}
$SEARCH = "srch-lab-foundry-$Suffixe"
$ST = "stlabfoundry$Suffixe"
$CONTENEUR = "contosoproducts"
Write-Host "Groupe $RG ($LOC) · Search $SEARCH · Stockage $ST" -ForegroundColor Cyan

# --- 1. Azure AI Search, niveau Free, authentification Entra ID + clé -------------------------
Write-Host "`n[1/5] Azure AI Search (Free)…" -ForegroundColor Cyan
az search service create -n $SEARCH -g $RG -l $LOC --sku free `
    --auth-options aadOrApiKey --aad-auth-failure-mode http401WithBearerChallenge `
    --tags lab=formation-foundry -o none
# Un seul service Free par abonnement : si cette commande échoue avec « free tier quota »,
# relancez avec --sku basic (environ 70 €/mois, à supprimer après la séance).

# --- 2. Compte de stockage et conteneur -------------------------------------------------------
Write-Host "[2/5] Compte de stockage…" -ForegroundColor Cyan
az storage account create -n $ST -g $RG -l $LOC --sku Standard_LRS --kind StorageV2 `
    --min-tls-version TLS1_2 --allow-blob-public-access false --tags lab=formation-foundry -o none
$cleStockage = az storage account keys list -n $ST -g $RG --query "[0].value" -o tsv
az storage container create --account-name $ST --account-key $cleStockage -n $CONTENEUR -o none

# --- 3. Les trois PDF du lab officiel ---------------------------------------------------------
Write-Host "[3/5] Téléchargement et dépôt des PDF Contoso…" -ForegroundColor Cyan
$tmp = Join-Path $env:TEMP "contoso-products"
New-Item -ItemType Directory -Force $tmp | Out-Null
$zip = Join-Path $tmp "contoso-products.zip"
Invoke-WebRequest -UseBasicParsing -OutFile $zip `
    "https://github.com/MicrosoftLearning/mslearn-ai-agents/raw/main/Labfiles/04-integrate-agent-with-foundry-iq/data/contoso-products.zip"
Expand-Archive -Force $zip $tmp
az storage blob upload-batch --account-name $ST --account-key $cleStockage -d $CONTENEUR `
    -s $tmp --pattern "*.pdf" --overwrite -o none
az storage blob list --account-name $ST --account-key $cleStockage -c $CONTENEUR --query "[].name" -o tsv

# --- 4. Les rôles (moindre privilège) ---------------------------------------------------------
Write-Host "[4/5] Attribution des rôles…" -ForegroundColor Cyan
$idSearch = az search service show -n $SEARCH -g $RG --query id -o tsv
# Le projet est une sous-ressource de la ressource Foundry : on construit son ID à la main
$idFoundry = az cognitiveservices account show -n $FOUNDRY -g $RG --query id -o tsv
$idProjet = "$idFoundry/projects/$PROJET"
$miProjet = az rest --method get --url "https://management.azure.com$($idProjet)?api-version=2025-06-01" `
    --query identity.principalId -o tsv
$moi = az ad signed-in-user show --query id -o tsv

# L'agent (identité managée du projet) lit la base : lecture seule, au niveau du SERVICE
# (un rôle limité à une base ne suffit pas pour le point de terminaison MCP).
az role assignment create --assignee-object-id $miProjet --assignee-principal-type ServicePrincipal `
    --role "Search Index Data Reader" --scope $idSearch -o none
# Vous créez les sources et la base avec votre identité Entra (pas de clé d'admin dans le code).
az role assignment create --assignee-object-id $moi --assignee-principal-type User `
    --role "Search Service Contributor" --scope $idSearch -o none
az role assignment create --assignee-object-id $moi --assignee-principal-type User `
    --role "Search Index Data Contributor" --scope $idSearch -o none

# --- 5. Mise à jour de .env -------------------------------------------------------------------
Write-Host "[5/5] Mise à jour de $fichierEnv" -ForegroundColor Cyan
$contenu = Get-Content $fichierEnv
$contenu = $contenu -replace '^SEARCH_SERVICE_NAME=.*$', "SEARCH_SERVICE_NAME=$SEARCH"
$contenu = $contenu -replace '^STORAGE_ACCOUNT_NAME=.*$', "STORAGE_ACCOUNT_NAME=$ST"
Set-Content -Path $fichierEnv -Value $contenu -Encoding utf8

Write-Host "`nTerminé. Les attributions de rôles peuvent mettre 1 à 5 minutes à s'appliquer." -ForegroundColor Green
Write-Host "Étape suivante : python lab-02-foundry-iq\solution\bonus_02_creer_base_foundry_iq.py"
