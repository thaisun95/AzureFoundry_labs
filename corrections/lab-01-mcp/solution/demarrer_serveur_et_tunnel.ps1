<#
Lab 1 · Solution des tâches 3.1 et 3.2 en une commande : tunnel + serveur MCP « Contoso Infra ».

L'énoncé fait : lancer le tunnel, noter son adresse, ARRÊTER le serveur, le relancer avec
MCP_ALLOWED_HOSTS. Ce script fait la même chose dans le bon ordre :
  1. ouvre le tunnel Dev Tunnels en arrière-plan et lit son adresse publique ;
  2. écrit cette adresse dans .env (racine du dépôt) (MCP_TUNNEL_HOST), pour 02_agent_mcp_interne.py ;
  3. lance le serveur avec MCP_API_KEY et MCP_ALLOWED_HOSTS = nom du tunnel (sinon : erreur 421) ;
  4. à l'arrêt (Ctrl+C), ferme le tunnel : le poste n'est plus exposé.

Prérequis, une seule fois : devtunnel user login
Usage (PowerShell, depuis le dossier corrections) :
    .\lab-01-mcp\solution\demarrer_serveur_et_tunnel.ps1
Puis, dans un second terminal :
    python lab-01-mcp\solution\tester_serveur.py https://<hôte>/mcp   (avec $env:MCP_API_KEY)
    python lab-01-mcp\solution\02_agent_mcp_interne.py
#>
$ErrorActionPreference = "Stop"
$racine = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$fichierEnv = Join-Path $racine ".env"
$python = Join-Path $racine ".venv\Scripts\python.exe"
$serveur = Join-Path $PSScriptRoot "serveur_mcp_infra.py"
$port = 8000

$cle = (Select-String -Path $fichierEnv -Pattern '^MCP_API_KEY=(.*)$').Matches[0].Groups[1].Value.Trim()
if (-not $cle) { throw "MCP_API_KEY est vide dans $fichierEnv" }

# 1. Le tunnel, en arrière-plan, sa sortie dans un fichier journal
$journal = Join-Path $env:TEMP "devtunnel-lab01.log"
Remove-Item $journal -ErrorAction SilentlyContinue
$tunnel = Start-Process devtunnel -ArgumentList "host -p $port --allow-anonymous" `
    -RedirectStandardOutput $journal -NoNewWindow -PassThru
Write-Host "Tunnel en cours d'ouverture (processus $($tunnel.Id))…"

$hote = $null
for ($i = 0; $i -lt 30 -and -not $hote; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $journal) {
        $m = Select-String -Path $journal -Pattern "https://([a-z0-9-]+-$port\.[a-z0-9]+\.devtunnels\.ms)" | Select-Object -First 1
        if ($m) { $hote = $m.Matches[0].Groups[1].Value }
    }
    if ($tunnel.HasExited) { Get-Content $journal; throw "devtunnel s'est arrêté. Avez-vous fait « devtunnel user login » ?" }
}
if (-not $hote) { Stop-Process -Id $tunnel.Id; Get-Content $journal; throw "Adresse du tunnel introuvable." }
Write-Host "Tunnel : https://$hote  ->  http://127.0.0.1:$port" -ForegroundColor Green

# 2. L'adresse dans .env
$contenu = Get-Content $fichierEnv
$contenu = $contenu -replace '^MCP_TUNNEL_HOST=.*$', "MCP_TUNNEL_HOST=$hote"
Set-Content -Path $fichierEnv -Value $contenu -Encoding utf8
Write-Host "MCP_TUNNEL_HOST=$hote écrit dans .env"
Write-Host "Point de terminaison MCP public : https://$hote/mcp (clé exigée dans l'en-tête x-api-key)`n" -ForegroundColor Cyan

# 3. Le serveur, au premier plan
$env:MCP_API_KEY = $cle
$env:MCP_ALLOWED_HOSTS = $hote
$env:MCP_PORT = "$port"
$env:PYTHONIOENCODING = "utf-8"
try {
    & $python $serveur
}
finally {
    # 4. On referme toujours le tunnel
    if (-not $tunnel.HasExited) { Stop-Process -Id $tunnel.Id -Force }
    Write-Host "`nTunnel fermé." -ForegroundColor Yellow
}
