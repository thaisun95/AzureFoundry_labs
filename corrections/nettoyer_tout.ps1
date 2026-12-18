<#
Supprime tout ce que les corrigés ont créé, dans le bon ordre. Demande confirmation.

Supprimé : agents lab01/lab02/lab04 et leurs connexions, guardrail lab04, base et source Foundry IQ,
service Azure AI Search et compte de stockage du lab 2 (noms lus dans .env).
Conservé, sauf -Modeles : les déploiements text-embedding-3-small et gpt-5.4-mini (aucun coût fixe).
Le lab 3 se nettoie seul.

Usage (PowerShell, depuis le dossier corrections) :
    .\nettoyer_tout.ps1
    .\nettoyer_tout.ps1 -Modeles      # supprime aussi les deux déploiements de modèles
#>
param([switch]$Modeles)
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$py = "..\.venv\Scripts\python.exe"
$env:PYTHONIOENCODING = "utf-8"

$e = @{}
Get-Content ..\.env | Where-Object { $_ -match '^\s*([A-Z_]+)=(.*)$' } | ForEach-Object { $e[$Matches[1]] = $Matches[2].Trim() }
$RG = $e["AZURE_RESOURCE_GROUP"]; $FOUNDRY = $e["FOUNDRY_ACCOUNT_NAME"]
$SEARCH = $e["SEARCH_SERVICE_NAME"]; $ST = $e["STORAGE_ACCOUNT_NAME"]

Write-Host "Vont être supprimés dans $RG : agents lab01-*, lab02-*, lab04-*, guardrail lab04-guardrail-agent,"
Write-Host "base Foundry IQ, service de recherche $SEARCH, stockage $ST" -NoNewline
if ($Modeles) { Write-Host ", déploiements text-embedding-3-small et gpt-5.4-mini" } else { Write-Host "" }
if ((Read-Host "Confirmer ? (oui/non)") -ne "oui") { Write-Host "Annulé."; exit 0 }

# 1. Agents et connexions (chaque script sait se nettoyer)
& $py lab-04-guardrails\solution\04_variante_outil_index.py --nettoyer
& $py lab-02-foundry-iq\solution\bonus_03_agent_foundry_iq.py --nettoyer
& $py lab-01-mcp\solution\02_agent_mcp_interne.py --nettoyer

# 2. Le guardrail (après les agents qui le référencent)
$idFoundry = az cognitiveservices account show -n $FOUNDRY -g $RG --query id -o tsv
az rest --method delete --url "https://management.azure.com$idFoundry/raiPolicies/lab04-guardrail-agent?api-version=2026-09-15-preview"

# 3. Foundry IQ puis ses ressources
if ($SEARCH) {
    & $py lab-02-foundry-iq\solution\bonus_02_creer_base_foundry_iq.py --nettoyer
    az search service delete -n $SEARCH -g $RG --yes
}
if ($ST) { az storage account delete -n $ST -g $RG --yes }

# 4. Option : les déploiements de modèles ajoutés pour les labs
if ($Modeles) {
    az cognitiveservices account deployment delete -n $FOUNDRY -g $RG --deployment-name text-embedding-3-small
    az cognitiveservices account deployment delete -n $FOUNDRY -g $RG --deployment-name gpt-5.4-mini
}
Write-Host "`nNettoyage terminé." -ForegroundColor Green
