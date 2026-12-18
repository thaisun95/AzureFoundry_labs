<#
Lab 5 · Solution · Vérifier un déploiement Foundry en réseau privé (modèle 19).

À lancer après le déploiement, depuis une machine qui a accès à Azure Resource Manager.
Les vérifications DNS « depuis le réseau virtuel » se font sur une machine du réseau (VPN, Bastion, rebond).

Usage :
    .\lab-05-infra-reseau-prive\solution\verifier_deploiement.ps1 -Rg rg-foundry-prive-test -Vnet <vnet> -Foundry <ressource>
#>
param(
    [Parameter(Mandatory)][string]$Rg,
    [Parameter(Mandatory)][string]$Vnet,
    [Parameter(Mandatory)][string]$Foundry,
    [string]$SousReseauAgents = "agent-subnet"
)
$ErrorActionPreference = "Continue"

Write-Host "1. Délégation du sous-réseau des agents (attendu : Microsoft.App/environments)" -ForegroundColor Cyan
az network vnet subnet show -g $Rg --vnet-name $Vnet -n $SousReseauAgents --query "delegations[].serviceName" -o tsv

Write-Host "`n2. Points de terminaison privés (attendu : Foundry, AI Search, Storage, Cosmos DB, Key Vault)" -ForegroundColor Cyan
az network private-endpoint list -g $Rg --query "[].{nom:name, etat:privateLinkServiceConnections[0].privateLinkServiceConnectionState.status}" -o table

Write-Host "`n3. Accès public de la ressource Foundry (attendu : Disabled)" -ForegroundColor Cyan
az cognitiveservices account show -n $Foundry -g $Rg --query properties.publicNetworkAccess -o tsv

Write-Host "`n4. Résolution DNS vue d'ici (depuis Internet : adresse publique ; depuis le réseau virtuel : 192.168.1.x)" -ForegroundColor Cyan
Resolve-DnsName "$Foundry.services.ai.azure.com" -ErrorAction SilentlyContinue | Select-Object Name, IPAddress | Format-Table

Write-Host "`nÀ faire depuis une machine du réseau virtuel :" -ForegroundColor Yellow
Write-Host "  - nslookup $Foundry.services.ai.azure.com  -> adresse privée"
Write-Host "  - créer un agent et lui poser une question (lab 1, exercice 2) -> réponse"
Write-Host "  - outil MCP vers le FQDN interne du serveur sur Container Apps -> mcp_call réussi"
