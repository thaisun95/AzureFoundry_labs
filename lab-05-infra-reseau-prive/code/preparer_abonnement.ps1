<#
Lab 5 · Préparer un abonnement de TEST au déploiement Foundry en réseau privé.

Enregistre les fournisseurs de ressources nécessaires (dont Microsoft.App et Microsoft.ContainerService,
souvent oubliés : sans eux, l'injection réseau des agents échoue), puis affiche leur état.
Aucune ressource n'est créée.

Usage (PowerShell, après az login et az account set --subscription <id>) :
    .\lab-05-infra-reseau-prive\code\preparer_abonnement.ps1
#>
$ErrorActionPreference = "Stop"
$fournisseurs = "Microsoft.KeyVault", "Microsoft.CognitiveServices", "Microsoft.Storage", "Microsoft.Search",
                "Microsoft.Network", "Microsoft.App", "Microsoft.ContainerService", "Microsoft.DocumentDB"

Write-Host "Abonnement : $(az account show --query name -o tsv)" -ForegroundColor Cyan
foreach ($ns in $fournisseurs) {
    az provider register --namespace $ns | Out-Null
    Write-Host "  enregistrement demandé : $ns"
}
Write-Host "`nÉtat (l'enregistrement peut prendre quelques minutes) :" -ForegroundColor Cyan
foreach ($ns in $fournisseurs) {
    $etat = az provider show --namespace $ns --query registrationState -o tsv
    Write-Host ("  {0,-30} {1}" -f $ns, $etat)
}
