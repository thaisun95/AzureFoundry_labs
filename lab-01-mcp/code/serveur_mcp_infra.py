"""Serveur MCP « Contoso Infra » : un outil interne fictif, exposé en Streamable HTTP.

Il simule un système interne (supervision réseau et procédures d'exploitation)
pour montrer comment un serveur MCP hébergé dans une architecture interne
devient utilisable par un agent Foundry, Copilot Studio ou Microsoft 365 Copilot.

Données 100 % fictives. Aucun appel vers un vrai système.

Lancement :
    python serveur_mcp_infra.py
Variables d'environnement (facultatives) :
    MCP_PORT           port d'écoute (défaut 8000)
    MCP_HOST           interface d'écoute (défaut 127.0.0.1)
    MCP_API_KEY        si défini, chaque requête doit porter l'en-tête x-api-key
    MCP_ALLOWED_HOSTS  noms d'hôte publics acceptés, séparés par des virgules
                       (par exemple le nom du tunnel : abcd-8000.euw.devtunnels.ms)
Point de terminaison MCP : http://<hôte>:<port>/mcp
"""

import os
from datetime import datetime, timezone

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

PORT = int(os.getenv("MCP_PORT", "8000"))
HOST = os.getenv("MCP_HOST", "127.0.0.1")
API_KEY = os.getenv("MCP_API_KEY", "")
ALLOWED_HOSTS = [h.strip() for h in os.getenv("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]

# Protection contre le DNS rebinding : seuls les hôtes listés sont acceptés.
# Derrière un tunnel ou une passerelle, ajoutez son nom public dans MCP_ALLOWED_HOSTS.
security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "[::1]:*", *ALLOWED_HOSTS, *[f"{h}:*" for h in ALLOWED_HOSTS]],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*", *[f"https://{h}" for h in ALLOWED_HOSTS]],
)

# stateless_http : chaque requête est autonome (pas de session à conserver),
# ce qui passe mieux à travers les proxys, les passerelles et les connecteurs.
mcp = FastMCP(
    "contoso-infra",
    instructions="Outils internes fictifs de Contoso : état des sites réseau, incidents en cours, procédures d'exploitation.",
    stateless_http=True,
    json_response=True,
    transport_security=security,
)

SITES = {
    "PAR-01": {"ville": "Paris", "etat": "nominal", "disponibilite_30j": 99.98, "equipe": "NOC Paris"},
    "LYO-02": {"ville": "Lyon", "etat": "degrade", "disponibilite_30j": 99.41, "equipe": "NOC Lyon"},
    "LIL-03": {"ville": "Lille", "etat": "nominal", "disponibilite_30j": 99.95, "equipe": "NOC Nord"},
    "MRS-04": {"ville": "Marseille", "etat": "maintenance", "disponibilite_30j": 99.87, "equipe": "NOC Sud"},
}

INCIDENTS = [
    {"id": "INC-1042", "site": "LYO-02", "gravite": "majeure", "statut": "ouvert",
     "resume": "Perte de redondance sur le lien de collecte Lyon Est", "ouvert_le": "2026-12-16T07:42:00Z"},
    {"id": "INC-1039", "site": "PAR-01", "gravite": "mineure", "statut": "resolu",
     "resume": "Alarme ventilation baie B12, remplacement effectué", "ouvert_le": "2026-12-14T21:05:00Z"},
    {"id": "INC-1045", "site": "MRS-04", "gravite": "mineure", "statut": "ouvert",
     "resume": "Maintenance programmée du routeur de cœur, fenêtre 22 h - 2 h", "ouvert_le": "2026-12-17T06:00:00Z"},
]

PROCEDURES = {
    "redondance": "PROC-07 : basculer le trafic sur le lien secondaire, ouvrir un ticket opérateur, prévenir le NOC régional sous 15 minutes.",
    "maintenance": "PROC-12 : publier l'avis 48 h avant, geler les changements, valider le retour arrière avant la fenêtre.",
    "ventilation": "PROC-03 : vérifier la température de la baie, déclencher l'intervention sur site si plus de 35 °C.",
}


@mcp.tool()
def obtenir_etat_site(code_site: str) -> dict:
    """Donne l'état d'un site réseau Contoso (nominal, degrade, maintenance), sa disponibilité sur 30 jours et l'équipe responsable.
    code_site : code du site, par exemple PAR-01, LYO-02, LIL-03 ou MRS-04."""
    site = SITES.get(code_site.strip().upper())
    if site is None:
        return {"erreur": f"Site inconnu : {code_site}. Sites connus : {', '.join(SITES)}"}
    return {"code_site": code_site.upper(), **site}


@mcp.tool()
def lister_incidents(statut: str = "ouvert") -> list[dict]:
    """Liste les incidents réseau Contoso filtrés par statut.
    statut : « ouvert », « resolu » ou « tous »."""
    statut = statut.strip().lower()
    if statut == "tous":
        return INCIDENTS
    return [i for i in INCIDENTS if i["statut"] == statut]


@mcp.tool()
def rechercher_procedure(mot_cle: str) -> str:
    """Cherche la procédure d'exploitation Contoso correspondant à un mot-clé (redondance, maintenance, ventilation)."""
    for cle, texte in PROCEDURES.items():
        if cle in mot_cle.lower():
            return texte
    return "Aucune procédure trouvée. Mots-clés connus : " + ", ".join(PROCEDURES)


@mcp.tool()
def heure_serveur() -> str:
    """Renvoie l'heure UTC du serveur : utile pour vérifier qu'un appel arrive bien jusqu'au serveur interne."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


app = mcp.streamable_http_app()


class ExigerCleApi:
    """Middleware ASGI minimal : refuse toute requête sans le bon en-tête x-api-key.
    Pour une démonstration uniquement ; en production, préférez OAuth 2.0 / Microsoft Entra ID
    portés par une passerelle (Azure API Management, par exemple)."""

    def __init__(self, inner, cle):
        self.inner, self.cle = inner, cle

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            entetes = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            if entetes.get("x-api-key") != self.cle:
                await JSONResponse({"erreur": "clé API absente ou invalide"}, status_code=401)(scope, receive, send)
                return
        await self.inner(scope, receive, send)


if __name__ == "__main__":
    asgi_app = ExigerCleApi(app, API_KEY) if API_KEY else app
    print(f"Serveur MCP Contoso Infra : http://{HOST}:{PORT}/mcp"
          f" ({'clé API exigée' if API_KEY else 'sans authentification'})")
    uvicorn.run(asgi_app, host=HOST, port=PORT, log_level="info")
