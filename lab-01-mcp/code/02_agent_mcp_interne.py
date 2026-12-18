"""Lab 1 · Exercice 4 (option) · L'agent Foundry appelle VOTRE serveur MCP « interne », en code.

Fichier À COMPLÉTER. Les parties « TODO » sont décrites dans l'énoncé (Lab01_Enonce.pdf, exercice 4).

Prérequis : le serveur tourne et le tunnel est ouvert (exercice 3), et MCP_TUNNEL_HOST est renseigné
dans le fichier .env à la racine du dossier (ex. abcd1234-8000.euw.devtunnels.ms, sans https:// ni /mcp).

Ce que vous allez montrer :
  1. la clé API ne va PAS dans la définition de l'agent : elle est rangée dans une CONNEXION de projet
     de type « Custom keys » (en-tête x-api-key), que l'outil MCP référence par son nom ;
  2. deux outils MCP sur le même agent, avec deux politiques d'approbation différentes ;
  3. allowed_tools : l'agent ne voit que les outils listés (moindre privilège).

Lancement (depuis la racine du dossier, .venv activé, après az login) :
    python lab-01-mcp/code/02_agent_mcp_interne.py
    python lab-01-mcp/code/02_agent_mcp_interne.py --question "État du site MRS-04 ?"
    python lab-01-mcp/code/02_agent_mcp_interne.py --nettoyer
"""

import os
import sys
from contextlib import suppress
from pathlib import Path

import requests
from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, MCPToolFilter, MCPToolRequireApproval, PromptAgentDefinition

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

AGENT = "lab01-agent-mcp"
CONNEXION = "lab01-contoso-infra"
HOTE = os.environ.get("MCP_TUNNEL_HOST", "").strip()
QUESTION = sys.argv[sys.argv.index("--question") + 1] if "--question" in sys.argv else \
    "Quels incidents sont ouverts, et quelle procédure appliquer pour le site de Lyon ?"
ID_PROJET = (f"/subscriptions/{os.environ['AZURE_SUBSCRIPTION_ID']}/resourceGroups/{os.environ['AZURE_RESOURCE_GROUP']}"
             f"/providers/Microsoft.CognitiveServices/accounts/{os.environ['FOUNDRY_ACCOUNT_NAME']}"
             f"/projects/{os.environ['FOUNDRY_PROJECT_NAME']}")
URL_CONNEXION = f"https://management.azure.com{ID_PROJET}/connections/{CONNEXION}?api-version=2026-11-01"

cred = DefaultAzureCredential()
projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=cred)
entetes_arm = {"Authorization": "Bearer " + cred.get_token("https://management.azure.com/.default").token}

if "--nettoyer" in sys.argv:
    with suppress(ResourceNotFoundError):
        projet.agents.delete(agent_name=AGENT)
    requests.delete(URL_CONNEXION, headers=entetes_arm, timeout=60)
    print(f"Agent {AGENT} et connexion {CONNEXION} supprimés.")
    sys.exit(0)

if not HOTE:
    sys.exit("Renseignez MCP_TUNNEL_HOST dans le fichier .env (nom d'hôte du tunnel, sans https:// ni /mcp).")
URL_MCP = f"https://{HOTE}/mcp"

# --- TODO 1 · La connexion « Custom keys » : le secret reste côté Foundry ----------------------
# Créez la connexion par un appel PUT sur URL_CONNEXION (en-têtes : entetes_arm), avec ce corps JSON :
#   {"properties": {
#       "category": "RemoteTool",            # un outil distant
#       "authType": "CustomKeys",            # des clés personnalisées
#       "target": URL_MCP,
#       "isSharedToAll": True,
#       "credentials": {"keys": {"x-api-key": <la valeur de MCP_API_KEY dans .env>}},
#       "metadata": {"type": "custom_MCP"}}}
# Puis appelez .raise_for_status() sur la réponse.
# TODO 1 : écrivez l'appel ici
print(f"Connexion {CONNEXION} -> {URL_MCP} (en-tête x-api-key)")

# --- Fourni · Le serveur public de l'exercice 1 -----------------------------------------------
outil_learn = MCPTool(server_label="microsoft_learn", server_url="https://learn.microsoft.com/api/mcp",
                      require_approval="always")

# --- TODO 2 · Le serveur interne, au moindre privilège -----------------------------------------
# Créez un MCPTool avec :
#   - server_label "contoso_infra", server_url URL_MCP ;
#   - project_connection_id=CONNEXION (c'est ainsi que l'outil trouve la clé) ;
#   - allowed_tools : seulement "obtenir_etat_site", "lister_incidents", "rechercher_procedure"
#     (l'outil heure_serveur doit rester invisible pour l'agent) ;
#   - require_approval : jamais pour ces trois outils de lecture, avec
#     MCPToolRequireApproval(never=MCPToolFilter(tool_names=[...]))
outil_infra = ...  # TODO 2

# --- TODO 3 · L'agent avec les deux serveurs ---------------------------------------------------
# Créez une nouvelle version de l'agent AGENT avec outil_learn ET outil_infra, et ces instructions :
# « Tu es l'assistant du NOC de Contoso. Pour l'état des sites, les incidents et les procédures,
#   utilise l'outil contoso_infra. Pour la documentation Microsoft, microsoft_learn.
#   Réponds en français, en liste à puces, sans inventer : si un outil échoue, dis-le. »
agent = ...  # TODO 3
print(f"Agent {agent.name}, version {agent.version} (deux serveurs MCP)\n")

# --- Fourni · La question, avec approbation automatique des éventuelles demandes ----------------
client = projet.get_openai_client(agent_name=AGENT)
conversation = client.conversations.create()
print(f"[utilisateur] {QUESTION}")
reponse = client.responses.create(conversation=conversation.id, input=QUESTION)
while demandes := [i for i in reponse.output if i.type == "mcp_approval_request"]:
    for d in demandes:
        print(f"  ? approbation demandée : {d.server_label}.{d.name} (approuvée automatiquement)")
    reponse = client.responses.create(conversation=conversation.id, input=[
        {"type": "mcp_approval_response", "approval_request_id": d.id, "approve": True} for d in demandes])

for item in reponse.output:
    if item.type == "mcp_list_tools":
        print(f"  outils vus par l'agent sur {item.server_label} : {[t.name for t in item.tools]}")
    elif item.type == "mcp_call":
        etat = f"ERREUR {item.error}" if getattr(item, "error", None) else "ok"
        print(f"  appel {item.server_label}.{item.name}({item.arguments}) -> {etat}")
print(f"\n[agent] {reponse.output_text}")
print("\nRegardez la console du serveur : chaque appel y apparaît, avec son code HTTP.")
