# Lab 6 · Exercice 3 · Appeler l'endpoint de l'agent en REST, sans Python ni SDK (fourni complet).
# Ce que fait n'importe quelle application : un jeton Entra ID, puis un POST sur /responses.
#
# Usage (PowerShell, az login fait) :
#   .\lab-06-evaluer-partager\code\appeler_endpoint.ps1 -Url "<URL Responses copiée dans le portail>"
#   .\lab-06-evaluer-partager\code\appeler_endpoint.ps1 -Url "<URL>" -Question "Qu'est-ce que Foundry IQ ?"

param(
    [Parameter(Mandatory = $true)][string]$Url,
    [string]$Question = "Comment publier un agent Foundry dans Teams ? Cite la documentation."
)

# L'URL doit viser /responses : on complète si vous avez copié la base du protocole
$base, $query = $Url.Split("?", 2)
if (-not $base.TrimEnd("/").EndsWith("/responses")) { $base = $base.TrimEnd("/") + "/responses" }
$cible = if ($query) { "$base`?$query" } else { $base }

# 1. Un jeton Entra ID pour Foundry (pas de clé API sur l'endpoint d'un agent)
$jeton = az account get-access-token --resource https://ai.azure.com --query accessToken -o tsv
if (-not $jeton) { throw "Pas de jeton : lancez az login." }

# 2. L'appel
$corps = @{ input = $Question } | ConvertTo-Json
Write-Host "POST $cible"
try {
    $r = Invoke-RestMethod -Method Post -Uri $cible -ContentType "application/json; charset=utf-8" `
        -Headers @{ Authorization = "Bearer $jeton" } -Body ([System.Text.Encoding]::UTF8.GetBytes($corps))
} catch {
    $code = $_.Exception.Response.StatusCode.value__
    Write-Host "Échec HTTP $code" -ForegroundColor Red
    if ($code -eq 401) { Write-Host "401 : jeton absent, expiré ou pour la mauvaise ressource (https://ai.azure.com)." }
    if ($code -eq 403) { Write-Host "403 : votre compte n'a pas de rôle qui autorise l'appel de cet agent." }
    if ($code -eq 404) { Write-Host "404 : URL fausse (nom de l'agent, du projet) ou agent supprimé." }
    throw
}

# 3. La réponse : les appels d'outils, puis le texte
$r.output | Where-Object { $_.type -eq "mcp_call" } | ForEach-Object { Write-Host "outil appelé : $($_.server_label).$($_.name)" }
$texte = ($r.output | Where-Object { $_.type -eq "message" } | ForEach-Object { $_.content } |
          Where-Object { $_.type -eq "output_text" } | ForEach-Object { $_.text }) -join "`n"
Write-Host "`n[agent] $texte"
Write-Host "`nIdentifiant de la réponse : $($r.id)"
